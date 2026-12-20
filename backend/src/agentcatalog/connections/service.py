"""Connect a user's account to a product, test it, and hand credentials to the executor.

Secrets go to the encrypted `SecretVault` only. MongoDB (`connections`) keeps what the
UI shows: which method, a masked hint, cookie *names*, expiry and the last test result.
A credential is saved only after a test call succeeds.
"""

from __future__ import annotations

import asyncio
import os
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlparse

import httpx
from dotenv import dotenv_values
from pydantic import BaseModel, SecretStr
from pymongo.asynchronous.database import AsyncDatabase

from agentcatalog.catalog.invocation import Credentials
from agentcatalog.catalog.repository import CatalogRepository, CatalogVersion, NotFound
from agentcatalog.catalog.store import now_iso
from agentcatalog.connections.probe import (
    CheckResult,
    CopiedRequest,
    CurlError,
    check_api_key,
    check_session,
    parse_curl,
    pick_test_action,
)
from agentcatalog.connections.secrets import SecretVault, mask
from agentcatalog.discovery.spec_finder import USER_AGENT, registrable_domain
from agentcatalog.discovery.url_guard import guarded_client
from agentcatalog.settings import REPO_ROOT

CONNECTIONS = "connections"
SESSION_HOURS_DEFAULT = 8
SESSION_HOURS_MAX = 24

ClientFactory = Callable[[], httpx.Client]


def default_client() -> httpx.Client:
    return guarded_client(USER_AGENT, timeout=20)


class ConnectError(ValueError):
    """The credential was not accepted; nothing was saved."""


class CheckInfo(BaseModel):
    ok: bool
    status_code: int | None
    detail: str
    target: str
    tested_at: str


class ApiKeyStatus(BaseModel):
    method_id: str
    hint: str
    source: str  # "entered" | "environment"
    test: CheckInfo


class SessionStatus(BaseModel):
    cookie_names: list[str]
    header_names: list[str]
    expires_at: str
    expired: bool = False
    test: CheckInfo


class ConnectionStatus(BaseModel):
    product: str
    api_key: ApiKeyStatus | None = None
    session: SessionStatus | None = None
    env_api_key_available: bool = False


def _info(result: CheckResult) -> CheckInfo:
    return CheckInfo(**result.__dict__, tested_at=now_iso())


def env_var_name(product: str) -> str:
    return f"{product.upper().replace('-', '_')}_API_KEY"


def env_api_key(product: str) -> str | None:
    """`<PRODUCT>_API_KEY` from the environment or the repo's .env (e.g. BREVO_API_KEY)."""
    name = env_var_name(product)
    value = os.environ.get(name) or dotenv_values(REPO_ROOT / ".env").get(name)
    return value.strip() if value and value.strip() else None


def credentials_for(vault: SecretVault, product: str) -> Credentials:
    """Everything the executor needs to call the product as this user (memory only)."""
    entry = vault.get(product)
    session = entry.get("session") or {}
    return Credentials(
        api_keys={k: SecretStr(v) for k, v in entry.get("api_keys", {}).items()},
        session_cookies={k: SecretStr(v) for k, v in session.get("cookies", {}).items()},
        session_headers={
            k: SecretStr(v) for k, v in {**session.get("context_headers", {}), **session.get("headers", {})}.items()
        },
    )


class ConnectionService:
    def __init__(
        self,
        db: AsyncDatabase,
        catalog: CatalogRepository,
        vault: SecretVault,
        client_factory: ClientFactory = default_client,
    ):
        self.items = db[CONNECTIONS]
        self.catalog = catalog
        self.vault = vault
        self.client_factory = client_factory

    async def _catalog(self, product: str) -> CatalogVersion:
        found = await self.catalog.latest(product)
        if found is None:
            raise NotFound(f"no catalog for {product}: run discovery first")
        return found

    async def status(self, product: str) -> ConnectionStatus:
        doc = await self.items.find_one({"_id": product}, {"_id": 0}) or {}
        status = ConnectionStatus(product=product, **doc, env_api_key_available=env_api_key(product) is not None)
        if status.session and "session" not in await asyncio.to_thread(self.vault.get, product):
            status.session.expired = True
        return status

    async def _save_status(self, product: str, field: str, value: BaseModel | None) -> None:
        update: dict[str, Any] = {"$set": {field: value.model_dump() if value else None, "updated_at": now_iso()}}
        await self.items.update_one({"_id": product}, update, upsert=True)

    # -- API key -------------------------------------------------------------------

    async def connect_api_key(
        self, product: str, method_id: str, api_key: str | None, use_env: bool = False
    ) -> ConnectionStatus:
        version = await self._catalog(product)
        methods = {m.id: m for m in version.meta.auth_methods if m.kind == "apiKey"}
        if method_id not in methods:
            raise ConnectError(f"{product} has no API key method {method_id!r}; known: {sorted(methods)}")
        key = env_api_key(product) if use_env else (api_key or "").strip()
        if not key:
            raise ConnectError(f"no API key given (or {env_var_name(product)} is not set)")
        result = await self._test_key(product, version, method_id, key)
        if not result.ok:
            raise ConnectError(f"test call failed: {result.detail} ({result.target})")
        await asyncio.to_thread(self.vault.set_api_key, product, method_id, key)
        status = ApiKeyStatus(
            method_id=method_id, hint=mask(key), source="environment" if use_env else "entered", test=_info(result)
        )
        await self._save_status(product, "api_key", status)
        return await self.status(product)

    async def _test_key(self, product: str, version: CatalogVersion, method_id: str, key: str) -> CheckResult:
        _, actions = await self.catalog.load_all(product, version.version)
        methods = [m for m in version.meta.auth_methods if m.id == method_id]
        # only actions that accept this method, so the test really uses the key
        usable = [a for a in actions if method_id in a.auth or not a.auth]
        action = pick_test_action(usable)
        if action is None:
            raise ConnectError("the catalog has no read-only action without inputs to test the key with")
        credentials = Credentials(api_keys={method_id: SecretStr(key)})

        def run() -> CheckResult:
            with self.client_factory() as client:
                return check_api_key(action, methods, credentials, client)

        return await asyncio.to_thread(run)

    # -- browser session ------------------------------------------------------------

    async def connect_session(
        self, product: str, curl: str, hours: int = SESSION_HOURS_DEFAULT, product_url: str | None = None
    ) -> ConnectionStatus:
        """No catalog is needed: it only gives the product's domain, and so does the URL the user typed."""
        try:
            copied = parse_curl(curl)
        except CurlError as exc:
            raise ConnectError(str(exc)) from None
        return await self.connect_copied(product, copied, hours, product_url)

    async def product_url(self, product: str, product_url: str | None = None) -> str:
        """The product's URL: from its catalog, else the one the user typed."""
        found = await self.catalog.latest(product)
        if found is not None:
            return found.meta.product_url
        if not product_url:
            raise NotFound(f"no catalog for {product}: enter the product URL first")
        return product_url

    async def connect_copied(
        self, product: str, copied: CopiedRequest, hours: int = SESSION_HOURS_DEFAULT, product_url: str | None = None
    ) -> ConnectionStatus:
        """Test a signed-in request (pasted as cURL, or seen in the sign-in window); keep its session if it works."""
        product_url = await self.product_url(product, product_url)
        if copied.method != "GET":
            raise ConnectError("copy a GET request: the test sends the request again, and only GET is safe to repeat")
        domain = registrable_domain(product_url)
        host = urlparse(copied.url).hostname or ""
        if not (host == domain or host.endswith("." + domain)):
            raise ConnectError(f"the request goes to {host}, not to {domain}: cookies are only sent to the product")
        if not copied.cookies and not copied.session_headers:
            raise ConnectError("the request has no cookies or auth headers: was it copied while signed in?")
        headers = {**copied.context_headers, **copied.session_headers}
        result = await self._test_session(copied.url, copied.cookies, headers)
        if not result.ok:
            raise ConnectError(f"test call failed: {result.detail} ({result.target})")
        hours = max(1, min(hours, SESSION_HOURS_MAX))
        expires_at = (datetime.now(UTC) + timedelta(hours=hours)).isoformat(timespec="seconds")
        await asyncio.to_thread(
            self.vault.set_session,
            product,
            copied.cookies,
            copied.session_headers,
            expires_at,
            copied.url,
            copied.context_headers,
        )
        status = SessionStatus(
            cookie_names=sorted(copied.cookies),
            header_names=sorted(copied.session_headers),
            expires_at=expires_at,
            test=_info(result),
        )
        await self._save_status(product, "session", status)
        return await self.status(product)

    async def _test_session(self, url: str, cookies: dict[str, str], headers: dict[str, str]) -> CheckResult:
        def run() -> CheckResult:
            with self.client_factory() as client:
                return check_session(url, cookies, headers, client)

        return await asyncio.to_thread(run)

    # -- test again / disconnect ------------------------------------------------------

    async def retest(self, product: str) -> ConnectionStatus:
        """Test the saved credentials again and record the results."""
        status = await self.status(product)
        secrets = await asyncio.to_thread(self.vault.get, product)
        if status.api_key and (key := secrets.get("api_keys", {}).get(status.api_key.method_id)):
            result = await self._test_key(product, await self._catalog(product), status.api_key.method_id, key)
            status.api_key.test = _info(result)
            await self._save_status(product, "api_key", status.api_key)
        if status.session and (session := secrets.get("session")):
            headers = {**session.get("context_headers", {}), **session["headers"]}
            result = await self._test_session(session["test_url"], session["cookies"], headers)
            status.session.test = _info(result)
            await self._save_status(product, "session", status.session)
        return await self.status(product)

    async def disconnect(self, product: str) -> None:
        await asyncio.to_thread(self.vault.delete, product)
        await self.items.delete_one({"_id": product})
