"""Connect an account: see the login methods, give an API key or a browser session, test it.

No response ever contains a secret: only masked hints, cookie names and test results.
"""

from __future__ import annotations

import asyncio
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field, field_validator

from agentcatalog.api.deps import get_browser_login, get_catalog_repo, get_connections
from agentcatalog.api.routes.discovery import normalize_url
from agentcatalog.catalog.model import product_slug
from agentcatalog.catalog.repository import CatalogRepository, NotFound
from agentcatalog.connections.browser_login import BrowserLogin, BrowserLoginStatus, LoginError
from agentcatalog.connections.service import (
    SESSION_HOURS_DEFAULT,
    SESSION_HOURS_MAX,
    ConnectError,
    ConnectionService,
    ConnectionStatus,
)
from agentcatalog.discovery.auth_detect import AuthOptions, detect_auth_options
from agentcatalog.discovery.public import product_name
from agentcatalog.discovery.url_guard import BlockedURL

router = APIRouter(prefix="/api/connections", tags=["connections"])
Connections = Annotated[ConnectionService, Depends(get_connections)]
Login = Annotated[BrowserLogin, Depends(get_browser_login)]


class ApiKeyIn(BaseModel):
    method_id: str = Field(max_length=100)
    api_key: str | None = Field(default=None, max_length=4096)
    use_env: bool = False  # use <PRODUCT>_API_KEY from the server's environment


class SessionIn(BaseModel):
    curl: str = Field(min_length=10, max_length=64_000)
    hours: int = Field(default=SESSION_HOURS_DEFAULT, ge=1, le=SESSION_HOURS_MAX)
    # the URL the user typed: with no catalog yet, it gives the product's domain
    product_url: str | None = Field(default=None, max_length=2048)

    @field_validator("curl")
    @classmethod
    def strip(cls, value: str) -> str:
        return value.strip()


class BrowserLoginIn(BaseModel):
    login_url: str = Field(max_length=2048)
    hours: int = Field(default=SESSION_HOURS_DEFAULT, ge=1, le=SESSION_HOURS_MAX)
    product_url: str | None = Field(default=None, max_length=2048)


def _bad(exc: Exception) -> HTTPException:
    return HTTPException(status.HTTP_400_BAD_REQUEST, str(exc))


@router.get("/options")
async def auth_options(
    repo: Annotated[CatalogRepository, Depends(get_catalog_repo)],
    product_url: Annotated[str, Query(max_length=2048)],
) -> AuthOptions:
    """How a user can connect to this product: API methods from its spec, and its login page."""
    try:
        url = normalize_url(product_url)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from None
    product = product_slug(product_name(url))
    found = await repo.latest(product)
    return await asyncio.to_thread(detect_auth_options, product, url, found.meta if found else None)


@router.get("/{product}")
async def connection_status(product: str, connections: Connections) -> ConnectionStatus:
    return await connections.status(product)


@router.put("/{product}/api-key")
async def connect_api_key(product: str, body: ApiKeyIn, connections: Connections) -> ConnectionStatus:
    """Test the key with a read-only call; save it (encrypted) only if the call works."""
    try:
        return await connections.connect_api_key(product, body.method_id, body.api_key, body.use_env)
    except NotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from None
    except ConnectError as exc:
        raise _bad(exc) from None


@router.put("/{product}/session")
async def connect_session(product: str, body: SessionIn, connections: Connections) -> ConnectionStatus:
    """Take a request copied from the signed-in web app; keep its cookies if replaying it works.
    Works before discovery: the product's domain comes from the catalog, else from `product_url`."""
    url = None
    if body.product_url:
        try:
            url = normalize_url(body.product_url)
        except ValueError as exc:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from None
        if product_slug(product_name(url)) != product:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, f"{body.product_url} is not the product {product}")
    try:
        return await connections.connect_session(product, body.curl, body.hours, url)
    except NotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from None
    except ConnectError as exc:
        raise _bad(exc) from None


@router.post("/{product}/browser-login")
async def start_browser_login(product: str, body: BrowserLoginIn, login: Login) -> BrowserLoginStatus:
    """Open the login page in a browser window shown in the page (noVNC); the user signs in there,
    and the first signed-in request the window sends is tested and saved like a pasted cURL."""
    url = None
    if body.product_url:
        try:
            url = normalize_url(body.product_url)
        except ValueError as exc:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from None
    try:
        return await login.start(product, body.login_url, body.hours, url)
    except NotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from None
    except LoginError as exc:
        raise _bad(exc) from None
    except BlockedURL as exc:
        raise _bad(exc) from None


@router.get("/{product}/browser-login")
async def browser_login_status(product: str, login: Login) -> BrowserLoginStatus:
    found = login.status()
    return found if found.product == product else BrowserLoginStatus(product=product)


@router.delete("/{product}/browser-login")
async def cancel_browser_login(product: str, login: Login) -> BrowserLoginStatus:
    return login.cancel()


@router.post("/{product}/test")
async def test_connection(product: str, connections: Connections) -> ConnectionStatus:
    try:
        return await connections.retest(product)
    except NotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from None


@router.delete("/{product}", status_code=status.HTTP_204_NO_CONTENT)
async def disconnect(product: str, connections: Connections) -> None:
    await connections.disconnect(product)
