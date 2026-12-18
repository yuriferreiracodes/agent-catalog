"""Discovery fetches URLs that come from users and from pages it reads. Without a
check, a user could make the server call itself or its private network
(`http://localhost:27017`, `http://mongo:27017`, cloud metadata at 169.254.169.254...).

`check_public_url` allows only http(s) URLs whose host resolves to public IP
addresses. It runs on every request, redirects included (see `guarded_client`).
"""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

import httpx


class BlockedURL(ValueError):
    pass


class UnresolvableHost(BlockedURL):
    """Not an attack, just a host that does not exist (common for guessed subdomains)."""


def _resolve(host: str) -> list[str]:
    try:
        return [info[4][0] for info in socket.getaddrinfo(host, None)]
    except socket.gaierror as exc:
        raise UnresolvableHost(f"cannot resolve host {host}") from exc


def check_public_url(url: str, resolve=_resolve) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise BlockedURL(f"only http and https URLs are allowed: {url}")
    if not parsed.hostname:
        raise BlockedURL(f"URL has no host: {url}")
    for address in resolve(parsed.hostname):
        ip = ipaddress.ip_address(address.split("%")[0])
        if not ip.is_global:
            raise BlockedURL(f"{parsed.hostname} points to a non-public address ({ip})")


def guarded_client(
    user_agent: str,
    timeout: float = 30,
    resolve=_resolve,
    transport: httpx.BaseTransport | None = None,
) -> httpx.Client:
    """An httpx client that checks every request, including each redirect hop."""

    def on_request(request: httpx.Request) -> None:
        check_public_url(str(request.url), resolve)

    return httpx.Client(
        headers={"User-Agent": user_agent},
        follow_redirects=True,
        timeout=timeout,
        event_hooks={"request": [on_request]},
        transport=transport,
    )
