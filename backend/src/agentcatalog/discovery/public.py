"""Public discovery pipeline: product URL -> specs -> catalog actions."""

from __future__ import annotations

from urllib.parse import urlparse

import httpx

from agentcatalog.catalog.model import Action, CatalogMeta
from agentcatalog.catalog.store import now_iso
from agentcatalog.discovery.openapi_extract import merge_public
from agentcatalog.discovery.spec_finder import Emit, SpecFinder, noop, registrable_domain


def product_name(url: str) -> str:
    return registrable_domain(url).split(".")[0].capitalize()


def discover_public(
    product_url: str,
    spec_urls: list[str] | None = None,
    emit: Emit = noop,
    client: httpx.Client | None = None,
) -> tuple[CatalogMeta, list[Action]]:
    """Find the specs (or read the ones the user gave) and turn them into actions."""
    with SpecFinder(client=client, emit=emit) as finder:
        result = finder.from_urls(spec_urls) if spec_urls else finder.discover(product_url)
    actions, auth = merge_public(result.specs, emit)
    emit("extract", f"Extracted {len(actions)} public actions from {len(result.specs)} specs", count=len(actions))
    # verify fetches these again later: the index page if there was one, else the spec itself
    index_urls = sorted({s.index_url for s in result.specs if s.index_url})
    meta = CatalogMeta(
        product=product_name(product_url),
        product_url=product_url if urlparse(product_url).scheme else f"https://{product_url}",
        generated_at=now_iso(),
        spec_sources=index_urls or [s.url for s in result.specs],
        auth_methods=auth,
    )
    return meta, actions
