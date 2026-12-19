import logging

import pytest
from cryptography.fernet import Fernet

from agentcatalog.connections import secrets
from agentcatalog.connections.secrets import RedactingFilter, SecretVault, mask, redactor, scrub_headers

KEY = "xkeysib-" + "a1" * 30  # looks like a real key, is not one


def test_vault_is_encrypted_on_disk_and_survives_restart(tmp_path):
    vault = SecretVault(tmp_path)
    vault.set_api_key("acme", "api-key", KEY)
    raw = (tmp_path / "vault.enc").read_bytes()
    assert KEY.encode() not in raw and b"acme" not in raw
    assert oct((tmp_path / "vault.enc").stat().st_mode)[-3:] == "600"
    assert SecretVault(tmp_path).get("acme") == {"api_keys": {"api-key": KEY}}


def test_wrong_secret_key_is_a_clear_error(tmp_path):
    SecretVault(tmp_path, Fernet.generate_key().decode()).set_api_key("acme", "api-key", KEY)
    with pytest.raises(RuntimeError, match="wrong SECRET_KEY"):
        SecretVault(tmp_path, Fernet.generate_key().decode())


def test_get_returns_a_copy(tmp_path):
    vault = SecretVault(tmp_path)
    vault.set_api_key("acme", "api-key", KEY)
    vault.get("acme")["api_keys"]["api-key"] = "changed"
    assert vault.get("acme")["api_keys"]["api-key"] == KEY


def test_expired_session_is_dropped(tmp_path, monkeypatch):
    vault = SecretVault(tmp_path)
    vault.set_session("acme", {"sid": "cookie-value-123"}, {}, "2026-01-01T08:00:00+00:00", "https://app.acme.test/me")
    monkeypatch.setattr(
        secrets, "_now", lambda: __import__("datetime").datetime.fromisoformat("2026-01-01T07:00:00+00:00")
    )
    assert "session" in vault.get("acme")
    monkeypatch.setattr(
        secrets, "_now", lambda: __import__("datetime").datetime.fromisoformat("2026-01-01T09:00:00+00:00")
    )
    assert "session" not in vault.get("acme")
    assert "session" not in SecretVault(tmp_path).get("acme")  # also removed from disk


def test_delete(tmp_path):
    vault = SecretVault(tmp_path)
    vault.set_api_key("acme", "api-key", KEY)
    vault.delete("acme")
    assert SecretVault(tmp_path).get("acme") == {}


def test_secrets_never_reach_the_logs(tmp_path, caplog):
    SecretVault(tmp_path).set_api_key("acme", "api-key", KEY)
    caplog.handler.addFilter(RedactingFilter())
    logging.getLogger("test").warning("calling with key %s", KEY)
    assert KEY not in caplog.text
    assert "calling with key ***" in caplog.text


def test_redaction_ignores_short_values():
    redactor.add("abc")
    assert redactor.redact("abc def") == "abc def"


def test_scrub_headers_and_mask():
    redactor.add(KEY)
    clean = scrub_headers({"Cookie": "sid=1", "X-CSRF-Token": "t", "api-key": KEY, "Accept": "application/json"})
    assert clean == {"Cookie": "***", "X-CSRF-Token": "***", "api-key": "***", "Accept": "application/json"}
    assert mask(KEY) == "xkey…a1a1" and mask("short") == "***"


def test_plain_words_are_settings_not_secrets():
    from agentcatalog.connections.secrets import Redactor

    r = Redactor()
    r.add("campaigns", "dark-mode", "s3ss10n-t0ken-abc", "averyveryverylongplainwordvalue")
    text = "email-campaigns-backend uses dark-mode; token s3ss10n-t0ken-abc; averyveryverylongplainwordvalue"
    assert r.redact(text) == "email-campaigns-backend uses dark-mode; token ***; ***"
