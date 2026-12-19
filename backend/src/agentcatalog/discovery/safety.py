"""Safety policy for AI-guided exploration of a real, signed-in account.

The LLM *proposes* the next step; this policy *decides*. Nothing here is about one
product: the rules read only what any web page shows (element text, role, link target).

Three layers, from the screen to the network:

1. **Interaction rules** (`SafetyPolicy.check`): only open links of the product's own
   domain and click visible elements. Never type, never upload, never submit a form,
   never click anything whose text, label or link looks destructive or costly
   (delete, send, publish, pay, upgrade, log out...), never repeat the same step.
2. **Limits** (`Limits`): steps, pages, LLM calls, time, and stopping after many
   useless steps in a row.
3. **Network guard** (`recorder.Recorder.hold_writes`): even if a click slips
   through, every write call to the product is recorded but **not sent**, and calls to
   private addresses are blocked.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any, Literal
from urllib.parse import urlsplit

from agentcatalog.discovery.recorder import LOGIN_PAGE, RISKY_LINK, follow_link

Kind = Literal["click", "open", "back", "done"]

# words on buttons and menu items that change or end something, in many apps
RISKY_TEXT = re.compile(
    r"\b(delete|remove|erase|destroy|purge|trash|archive|discard|clear|empty|reset|revoke|deactivate|disable|"
    r"suspend|cancel|close account|unsubscribe|block|blacklist|ban|log ?out|sign ?out|log ?off|"
    r"send|resend|publish|unpublish|schedule|launch|activate|go live|submit|confirm|approve|apply|save|"
    r"import|upload|export|download|sync|migrate|duplicate|copy|clone|merge|move|transfer|"
    r"pay|buy|purchase|checkout|subscribe|upgrade|downgrade|billing|invoice|add credits|top ?up|"
    r"invite|share|connect|disconnect|install|uninstall|integrate|authorize|"
    r"test (email|sms|message)|call|dial|print)\b",
    re.IGNORECASE,
)
UNSAFE_ROLES = {"textbox", "searchbox", "combobox", "checkbox", "radio", "switch", "slider", "spinbutton", "option"}
UNSAFE_TAGS = {"input", "textarea", "select", "option", "label"}


@dataclass
class Element:
    """One thing on the screen the explorer may use. Built by the page script."""

    id: str
    tag: str
    text: str
    role: str = ""
    href: str = ""
    type: str = ""
    in_form: bool = False
    in_nav: bool = False

    @property
    def signature(self) -> str:
        return f"{self.tag}|{self.role}|{self.text.lower()}|{_path(self.href)}"


@dataclass
class Decision:
    kind: Kind
    element_id: str | None = None
    reason: str = ""


@dataclass
class Verdict:
    allowed: bool
    reason: str = ""


def _path(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.netloc}{parts.path}" if url else ""


@dataclass
class Limits:
    max_steps: int = 40
    max_pages: int = 30
    max_llm_calls: int = 60
    max_seconds: float = 600
    max_idle_steps: int = 8  # steps in a row that found no new call and no new page

    def __post_init__(self) -> None:
        if min(self.max_steps, self.max_pages, self.max_llm_calls, self.max_idle_steps) < 1 or self.max_seconds <= 0:
            raise ValueError("every limit must be positive")


@dataclass
class Budget:
    """Counts what the run has used, and says when to stop."""

    limits: Limits
    started: float = field(default_factory=time.monotonic)
    steps: int = 0
    llm_calls: int = 0
    pages: set[str] = field(default_factory=set)
    idle: int = 0

    def stop_reason(self) -> str | None:
        if self.steps >= self.limits.max_steps:
            return f"step limit reached ({self.limits.max_steps})"
        if len(self.pages) >= self.limits.max_pages:
            return f"page limit reached ({self.limits.max_pages})"
        if self.llm_calls >= self.limits.max_llm_calls:
            return f"LLM call limit reached ({self.limits.max_llm_calls})"
        if time.monotonic() - self.started >= self.limits.max_seconds:
            return f"time limit reached ({int(self.limits.max_seconds)} s)"
        if self.idle >= self.limits.max_idle_steps:
            return f"{self.idle} steps in a row found nothing new"
        return None


class SafetyPolicy:
    def __init__(self, domain: str):
        self.domain = domain
        self.tried: set[str] = set()  # page + element signature

    def element_risk(self, element: Element) -> str | None:
        """Why this element must never be used, or None. Used to hide it from the LLM too."""
        if element.tag in UNSAFE_TAGS or element.role in UNSAFE_ROLES:
            return "form fields are never touched"
        if element.type in ("submit", "reset", "file") or (element.in_form and element.tag == "button"):
            return "forms are never submitted"
        words = f"{element.text} {element.href}"
        if RISKY_TEXT.search(element.text) or (element.href and RISKY_LINK.search(words)):
            return "looks like it changes or ends something"
        if element.href and not element.href.startswith(("http://", "https://", "#", "/")):
            return "not a web link"  # javascript:, mailto:, tel:, data:
        if element.href.startswith(("http://", "https://")) and not follow_link(element.href, self.domain):
            return "leaves the product, or a login or file link"
        return None

    def check(self, decision: Decision, elements: dict[str, Element], page_key: str) -> Verdict:
        if decision.kind in ("back", "done"):
            return Verdict(True)
        element = elements.get(decision.element_id or "")
        if element is None:
            return Verdict(False, f"no element {decision.element_id!r} on this screen")
        if decision.kind == "open" and not element.href.startswith(("http://", "https://")):
            return Verdict(False, "only links can be opened; use click")
        risk = self.element_risk(element)
        if risk:
            return Verdict(False, f"'{element.text[:40]}': {risk}")
        key = f"{page_key}|{element.signature}"
        if key in self.tried:
            return Verdict(False, f"'{element.text[:40]}' was already tried on this page")
        self.tried.add(key)
        return Verdict(True)


def is_login_page(url: str) -> bool:
    parts = urlsplit(url)
    return bool(LOGIN_PAGE.search(f"{parts.hostname}{parts.path}"))


def to_elements(items: list[dict[str, Any]]) -> dict[str, Element]:
    out = {}
    for item in items:
        element = Element(
            id=str(item.get("id", "")),
            tag=str(item.get("tag", "")).lower(),
            text=str(item.get("text", ""))[:80],
            role=str(item.get("role", "")).lower(),
            href=str(item.get("href", "")),
            type=str(item.get("type", "")).lower(),
            in_form=bool(item.get("in_form")),
            in_nav=bool(item.get("in_nav")),
        )
        if element.id:
            out[element.id] = element
    return out
