"""Where secrets live, and how they stay out of logs.

* `SecretVault`: API keys and browser sessions, encrypted (Fernet) in one file under
  `DATA_DIR` (git-ignored; a Docker volume in Compose). Never in MongoDB, the catalog,
  evidence or the repo. The key comes from `SECRET_KEY`; without it, a key file is
  created next to the vault with owner-only permissions (fine for a local tool).
* Sessions expire (`expires_at`): they are temporary credentials.
* `Redactor`: every secret the app loads is registered; a logging filter replaces it
  with *** in every log record, and `redact()` does the same for evidence text.
"""

from __future__ import annotations

import json
import logging
import os
import re
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

REDACTED = "***"
MIN_SECRET_LENGTH = 6  # shorter values would redact normal words
# a short plain word (a cookie like `selected_app=campaigns`) is a setting, not a credential:
# hiding it would hide that word everywhere (`email-campaigns-backend.brevo.com`)
PLAIN_WORD = re.compile(r"[A-Za-z]+([_-][A-Za-z]+)*")
PLAIN_WORD_MAX = 20


def _plain_word(value: str) -> bool:
    return len(value) <= PLAIN_WORD_MAX and PLAIN_WORD.fullmatch(value) is not None


class Redactor:
    def __init__(self) -> None:
        self._secrets: set[str] = set()
        self._lock = threading.Lock()

    def add(self, *values: str | None) -> None:
        with self._lock:
            self._secrets.update(v for v in values if v and len(v) >= MIN_SECRET_LENGTH and not _plain_word(v))

    def redact(self, text: str) -> str:
        with self._lock:
            secrets = sorted(self._secrets, key=len, reverse=True)
        for secret in secrets:
            text = text.replace(secret, REDACTED)
        return text


redactor = Redactor()


class RedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        clean = redactor.redact(message)
        if clean != message:
            record.msg, record.args = clean, None
        return True


def install_log_redaction() -> None:
    """Attach the filter to every handler of the root logger (and uvicorn's)."""
    for name in ("", "uvicorn", "uvicorn.error", "uvicorn.access"):
        for handler in logging.getLogger(name).handlers:
            if not any(isinstance(f, RedactingFilter) for f in handler.filters):
                handler.addFilter(RedactingFilter())


SECRET_HEADER = re.compile(r"(authorization|cookie|api[-_]?key|token|secret|session|csrf|xsrf|password)", re.I)


def scrub_headers(headers: dict[str, str]) -> dict[str, str]:
    """Headers safe to write into evidence: secret ones keep their name, not their value."""
    return {k: REDACTED if SECRET_HEADER.search(k) else redactor.redact(v) for k, v in headers.items()}


def mask(secret: str) -> str:
    """A hint that helps the user recognise a secret without showing it."""
    return f"{secret[:4]}…{secret[-4:]}" if len(secret) >= 16 else REDACTED


def _now() -> datetime:
    return datetime.now(UTC)


class SecretVault:
    """{product: {"api_keys": {method_id: key}, "session": {...}}}, encrypted at rest."""

    def __init__(self, data_dir: Path, secret_key: str | None = None):
        self.path = data_dir / "vault.enc"
        self._fernet = Fernet(secret_key.encode() if secret_key else self._local_key(data_dir))
        self._lock = threading.Lock()
        self._data: dict[str, Any] = self._load()
        for product in self._data.values():
            redactor.add(*product.get("api_keys", {}).values())
            session = product.get("session") or {}
            redactor.add(*session.get("cookies", {}).values(), *session.get("headers", {}).values())

    @staticmethod
    def _local_key(data_dir: Path) -> bytes:
        data_dir.mkdir(parents=True, exist_ok=True)
        key_file = data_dir / "secret.key"
        if not key_file.exists():
            key_file.write_bytes(Fernet.generate_key())
            os.chmod(key_file, 0o600)
        return key_file.read_bytes().strip()

    def _load(self) -> dict[str, Any]:
        if not self.path.exists():
            return {}
        try:
            return json.loads(self._fernet.decrypt(self.path.read_bytes()))
        except InvalidToken as exc:
            raise RuntimeError(f"cannot decrypt {self.path}: wrong SECRET_KEY?") from exc

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_bytes(self._fernet.encrypt(json.dumps(self._data).encode()))
        os.chmod(tmp, 0o600)
        tmp.replace(self.path)  # atomic: never a half-written vault

    def set_api_key(self, product: str, method_id: str, key: str) -> None:
        redactor.add(key)
        with self._lock:
            self._data.setdefault(product, {}).setdefault("api_keys", {})[method_id] = key
            self._save()

    def set_session(
        self,
        product: str,
        cookies: dict[str, str],
        headers: dict[str, str],
        expires_at: str,
        test_url: str,
        context_headers: dict[str, str] | None = None,
    ) -> None:
        """`headers` are secret (auth, CSRF). `context_headers` are not (User-Agent, Origin)
        but must be sent with the session; they are not masked in logs.
        `test_url` is the request the user copied: kept to test the session again later."""
        redactor.add(*cookies.values(), *headers.values())
        with self._lock:
            self._data.setdefault(product, {})["session"] = {
                "cookies": cookies,
                "headers": headers,
                "context_headers": context_headers or {},
                "expires_at": expires_at,
                "test_url": test_url,
            }
            self._save()

    def get(self, product: str) -> dict[str, Any]:
        """The product's secrets; an expired session is dropped."""
        with self._lock:
            entry = self._data.get(product, {})
            session = entry.get("session")
            if session and datetime.fromisoformat(session["expires_at"]) <= _now():
                entry.pop("session")
                self._save()
            return json.loads(json.dumps(entry))  # a copy, so callers cannot change the vault

    def delete(self, product: str) -> None:
        with self._lock:
            if self._data.pop(product, None) is not None:
                self._save()
