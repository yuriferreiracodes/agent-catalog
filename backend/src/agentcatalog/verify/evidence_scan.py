"""Check committed evidence for secrets and personal data before it leaves the machine.

Independent from `discovery/redact.py` on purpose (like the spec verifier): its own
patterns, so a bug in the redaction is caught here instead of copied.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

PATTERNS = {
    "email": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    "jwt": re.compile(r"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}"),
    "api key": re.compile(r"xkeysib-|xsmtpsib-|sk-[A-Za-z0-9]{16,}|AKIA[0-9A-Z]{16}"),
    # long hex, or a long run of letters AND digits (ids and paths have no digits, or have dots/slashes)
    "long token": re.compile(
        r"\b[0-9a-f]{32,}\b|\b(?=[A-Za-z0-9+_-]*\d)(?=[A-Za-z0-9+_-]*[A-Za-z])[A-Za-z0-9+_-]{40,}\b"
    ),
}
SECRET_HEADERS = re.compile(r"^(cookie|set-cookie|authorization|.*(token|csrf|xsrf|api-?key|session|secret).*)$", re.I)


def _headers(sample: dict[str, Any]) -> list[tuple[str, str]]:
    found = []
    for part in ("request", "response"):
        for name, value in ((sample.get(part) or {}).get("headers") or {}).items():
            found.append((name, str(value)))
    return found


def _is_words(value: str) -> bool:
    """A snake_case name made of short words, like a long action id (`get_the_iso4217_currency_code`):
    not a token. A token has long random parts, or digits in many parts."""
    parts = value.split("_")
    return (
        len(parts) >= 4
        and all(re.fullmatch(r"[a-z][a-z0-9]{0,11}", p) for p in parts)
        and sum(any(c.isdigit() for c in p) for p in parts) <= 1
    )


def scan_file(path: Path) -> list[str]:
    problems = []
    text = path.read_text()
    for label, pattern in PATTERNS.items():
        found = (m.group() for m in pattern.finditer(text))
        if (match := next((m for m in found if label != "long token" or not _is_words(m)), None)) is not None:
            problems.append(f"{path.name}: looks like {label} ({match[:6]}...)")
    try:
        data = json.loads(text)
    except ValueError:
        return [*problems, f"{path.name}: not valid JSON"]
    if data.get("redacted") is not True:
        problems.append(f"{path.name}: not marked as redacted")
    for sample in data.get("samples", []):
        for name, value in _headers(sample):
            if name.lower() in ("cookie", "set-cookie"):
                problems.append(f"{path.name}: has a {name} header")
            elif SECRET_HEADERS.match(name) and value != "***":
                problems.append(f"{path.name}: header {name} is not redacted")
    return problems


def scan_evidence(directory: Path) -> list[str]:
    """Every problem in every capture file under `directory` (empty list = clean)."""
    return [problem for path in sorted(directory.rglob("*.json")) for problem in scan_file(path)]
