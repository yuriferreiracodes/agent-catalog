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
   through, every write call (to any domain) is **not sent**, the product's own ones are
   recorded, and calls to private addresses are blocked.

"Submit forms" mode (`submit_forms=True`, off by default): to find the product's private
*writes*, the explorer may also fill a form with test values (`fill`, values chosen by
code, never by the LLM) and click its save / create button. Only the words that submit a
form are allowed (save, submit, confirm, apply); destructive or costly ones (delete, send,
publish, pay, invite...) stay refused. The network guard is what makes this safe: the
write is recorded and answered with a fake `200 {}`, nothing reaches the product.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any, Literal
from urllib.parse import urlsplit

from agentcatalog.discovery.recorder import LOGIN_PAGE, RISKY_LINK, follow_link

Kind = Literal["click", "open", "back", "done", "fill"]

# Words on buttons, menus and tabs that change or end something, or cost money, in the
# languages a web app is most often shown in. Whole words only: "Senders" is not "send".
RISKY_WORDS = {
    "en": "delete|remove|erase|destroy|purge|trash|archive|discard|clear|empty|reset|revoke|deactivate|disable|"
    "suspend|cancel|close account|unsubscribe|block|blacklist|ban|log ?out|sign ?out|log ?off|"
    "send|resend|publish|unpublish|schedule|launch|activate|go live|submit|confirm|approve|apply|save|"
    "import|upload|export|download|sync|migrate|duplicate|copy|clone|merge|move|transfer|"
    "pay|payments?|buy|purchase|checkout|subscribe|upgrade|downgrade|billing|invoices?|credits|top ?up|"
    "invite|share|connect|disconnect|install|uninstall|integrate|authorize|test (email|sms|message)|call|dial|print",
    "pt": "excluir|apagar|remover|deletar|eliminar|descartar|arquivar|limpar|redefinir|revogar|desativar|suspender|"
    "cancelar|descadastrar|bloquear|sair|desconectar|encerrar sessão|enviar|reenviar|publicar|agendar|lançar|"
    "ativar|confirmar|aprovar|aplicar|salvar|gravar|importar|exportar|baixar|sincronizar|duplicar|copiar|clonar|"
    "mesclar|mover|transferir|pagar|pagamentos?|comprar|assinar|atualizar (o )?plano|fazer upgrade|faturamento|"
    "cobrança|faturas?|créditos|convidar|compartilhar|conectar|instalar|desinstalar|integrar|autorizar|imprimir|ligar",
    "es": "eliminar|borrar|quitar|archivar|vaciar|restablecer|revocar|desactivar|cancelar|darse de baja|bloquear|"
    "cerrar sesión|salir|desconectar|enviar|reenviar|publicar|programar|lanzar|activar|confirmar|aprobar|aplicar|"
    "guardar|importar|exportar|descargar|subir|sincronizar|duplicar|copiar|clonar|fusionar|mover|transferir|pagar|"
    "pagos?|comprar|suscribirse|mejorar (el )?plan|facturación|facturas?|créditos|invitar|compartir|conectar|"
    "instalar|desinstalar|integrar|autorizar|imprimir|llamar",
    "fr": "supprimer|effacer|retirer|archiver|vider|réinitialiser|révoquer|désactiver|annuler|se désabonner|bloquer|"
    "déconnexion|se déconnecter|envoyer|renvoyer|publier|programmer|planifier|lancer|activer|confirmer|approuver|"
    "appliquer|enregistrer|sauvegarder|importer|exporter|télécharger|synchroniser|dupliquer|copier|cloner|"
    "fusionner|déplacer|transférer|payer|paiements?|acheter|s'abonner|mettre à niveau|facturation|factures?|"
    "crédits|inviter|partager|connecter|installer|désinstaller|intégrer|autoriser|imprimer|appeler",
    "de": "löschen|entfernen|archivieren|leeren|zurücksetzen|widerrufen|deaktivieren|kündigen|abbrechen|abmelden|"
    "abbestellen|blockieren|senden|versenden|veröffentlichen|planen|starten|aktivieren|bestätigen|genehmigen|"
    "anwenden|speichern|importieren|exportieren|herunterladen|hochladen|synchronisieren|duplizieren|kopieren|"
    "zusammenführen|verschieben|übertragen|bezahlen|zahlungen?|kaufen|abonnieren|upgraden|rechnungen?|abrechnung|"
    "guthaben|einladen|teilen|verbinden|installieren|autorisieren|drucken|anrufen",
    "it": "elimina|eliminare|rimuovi|cancella|archivia|svuota|reimposta|revoca|disattiva|annulla|disiscriviti|blocca|"
    "esci|disconnetti|invia|pubblica|programma|avvia|attiva|conferma|approva|applica|salva|importa|esporta|scarica|"
    "carica|sincronizza|duplica|copia|clona|unisci|sposta|trasferisci|paga|pagamenti|pagamento|acquista|abbonati|"
    "fatturazione|fatture|fattura|crediti|invita|condividi|connetti|installa|autorizza|stampa|chiama",
}
RISKY_TEXT = re.compile(r"\b(" + "|".join(RISKY_WORDS.values()) + r")\b", re.IGNORECASE)
# Risky words that only submit a form: allowed in "submit forms" mode, where every write is held back.
SUBMIT_WORDS = {
    "save", "submit", "confirm", "apply",
    "salvar", "gravar", "confirmar", "aplicar",
    "guardar", "aprobar",
    "enregistrer", "sauvegarder", "confirmer", "appliquer",
    "speichern", "bestätigen", "anwenden",
    "salva", "conferma", "applica",
}  # fmt: skip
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
    in_dialog: bool = False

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
    def __init__(self, domain: str, submit_forms: bool = False):
        self.domain = domain
        self.submit_forms = submit_forms
        self.tried: set[str] = set()  # see tried_key
        self.failed: set[str] = set()  # elements whose click failed (covered, not clickable)

    @staticmethod
    def tried_key(element: Element, page_key: str) -> str:
        """Navigation is the same on every page: a menu item is tried once in the whole run.
        Anything else is tried once per page."""
        return element.signature if element.in_nav else f"{page_key}|{element.signature}"

    def usable(self, element: Element, page_key: str) -> bool:
        """Shown to the LLM: safe, not tried yet, never failed."""
        return (
            self.element_risk(element) is None
            and self.tried_key(element, page_key) not in self.tried
            and element.signature not in self.failed
        )

    def element_risk(self, element: Element) -> str | None:
        """Why this element must never be used, or None. Used to hide it from the LLM too."""
        if element.tag in UNSAFE_TAGS or element.role in UNSAFE_ROLES:
            return "form fields are never touched"
        if element.type in ("reset", "file"):
            return "forms are never reset and files never uploaded"
        submits = element.type == "submit" or (element.in_form and element.tag == "button")
        if submits and not self.submit_forms:
            return "forms are never submitted"
        words = f"{element.text} {element.href}"
        if self._risky_text(element.text) or (element.href and RISKY_LINK.search(words)):
            return "looks like it changes or ends something"
        if element.href and not element.href.startswith(("http://", "https://", "#", "/")):
            return "not a web link"  # javascript:, mailto:, tel:, data:
        if element.href.startswith(("http://", "https://")) and not follow_link(element.href, self.domain):
            return "leaves the product, or a login or file link"
        return None

    def _risky_text(self, text: str) -> bool:
        found = {m.group(1).lower() for m in RISKY_TEXT.finditer(text)}
        if self.submit_forms:
            found -= SUBMIT_WORDS  # "Save" submits a form; the held-back write makes it safe
        return bool(found)

    def check(self, decision: Decision, elements: dict[str, Element], page_key: str) -> Verdict:
        if decision.kind in ("back", "done"):
            return Verdict(True)
        if decision.kind == "fill":
            if not self.submit_forms:
                return Verdict(False, "forms are filled only in the 'submit forms' mode")
            key = f"fill|{page_key}"
            if key in self.tried:
                return Verdict(False, "this form was already filled; click its save / create button")
            self.tried.add(key)
            return Verdict(True)
        element = elements.get(decision.element_id or "")
        if element is None:
            return Verdict(False, f"no element {decision.element_id!r} on this screen")
        if decision.kind == "open" and not element.href.startswith(("http://", "https://")):
            return Verdict(False, "only links can be opened; use click")
        risk = self.element_risk(element)
        if risk:
            return Verdict(False, f"'{element.text[:40]}': {risk}")
        key = self.tried_key(element, page_key)
        if key in self.tried or element.signature in self.failed:
            return Verdict(False, f"'{element.text[:40]}' was already tried")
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
            in_dialog=bool(item.get("in_dialog")),
        )
        if element.id:
            out[element.id] = element
    return out
