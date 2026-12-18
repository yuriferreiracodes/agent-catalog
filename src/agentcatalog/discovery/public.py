"""Public discovery pipeline: product URL -> specs -> catalog actions."""

from __future__ import annotations

from urllib.parse import urlparse

from agentcatalog.catalog.model import Action, CatalogMeta
from agentcatalog.catalog.store import now_iso
from agentcatalog.discovery.openapi_extract import merge_public
from agentcatalog.discovery.spec_finder import Emit, SpecFinder, _noop, registrable_domain


def product_name(url: str) -> str:
    return registrable_domain(url).split(".")[0].capitalize()


def discover_public(product_url: str, emit: Emit = _noop) -> tuple[CatalogMeta, list[Action]]:
    finder = SpecFinder(emit=emit)
    result = finder.discover(product_url)
    actions, auth = merge_public(result.specs)
    emit("extract", f"Extracted {len(actions)} public actions from {len(result.specs)} specs", count=len(actions))
    # the "index" URL that discovery followed is what verify fetches again later
    index_urls = sorted({s.found_via.split("-> index ")[-1] for s in result.specs if "-> index " in s.found_via})
    meta = CatalogMeta(
        product=product_name(product_url),
        product_url=product_url if urlparse(product_url).scheme else f"https://{product_url}",
        generated_at=now_iso(),
        spec_sources=index_urls or [s.url for s in result.specs],
        auth_methods=auth,
    )
    return meta, actions
