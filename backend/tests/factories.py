"""Small builders for catalog objects used in many tests."""

from agentcatalog.catalog.model import Action, AuthMethod, CatalogMeta, Parameter, RequestBody, Response, Source


def action(action_id: str = "contacts_create", method: str = "POST", path: str = "/contacts", **extra) -> Action:
    fields = {
        "id": action_id,
        "name": action_id.replace("_", " "),
        "visibility": "public",
        "effect": "read" if method == "GET" else ("delete" if method == "DELETE" else "write"),
        "method": method,
        "base_url": "https://api.acme.test/v3",
        "path": path,
        "auth": ["api-key"],
        "sources": [Source(kind="openapi", ref="https://acme.test/spec.json", operation_id=action_id)],
    }
    return Action(**(fields | extra))


def contact_actions() -> list[Action]:
    return [
        action(
            "contacts_create",
            request_body=RequestBody(
                required=True,
                content={
                    "application/json": {
                        "type": "object",
                        "required": ["email"],
                        "properties": {
                            "email": {"type": "string"},
                            "listIds": {"type": "array", "items": {"type": "integer"}},
                        },
                    }
                },
            ),
            responses={"201": Response(description="created", content={"application/json": {"type": "object"}})},
        ),
        action(
            "contacts_get",
            "GET",
            "/contacts/{identifier}",
            parameters=[
                Parameter(name="identifier", location="path", required=True, schema={"type": "string"}),
                Parameter(name="fields", location="query", schema={"type": "array", "items": {"type": "string"}}),
            ],
        ),
        action(
            "contacts_delete",
            "DELETE",
            "/contacts/{identifier}",
            parameters=[Parameter(name="identifier", location="path", required=True, schema={"type": "string"})],
        ),
    ]


API_KEY = AuthMethod(id="api-key", kind="apiKey", location="header", name="api-key")
SESSION = AuthMethod(id="session", kind="session")


def meta(product: str = "Acme") -> CatalogMeta:
    return CatalogMeta(
        product=product,
        product_url="https://acme.test",
        generated_at="2026-01-01T00:00:00+00:00",
        auth_methods=[API_KEY, SESSION],
    )
