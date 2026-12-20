"""The command line, end to end on a throw-away MongoDB and temp folders. The network is mocked: the spec is
served by a fake transport, and verify reads the same document."""

import functools
import json
import sys

import httpx
import pytest

from agentcatalog import cli
from agentcatalog.discovery.public import discover_public
from agentcatalog.settings import get_settings
from agentcatalog.verify.service import verify_actions

from .har import acme_app
from .test_verify_catches_mismatches import SPEC

SPEC_URL = "https://docs.acme.test/openapi.json"


def fake_spec(request: httpx.Request) -> httpx.Response:
    if str(request.url) == SPEC_URL:
        return httpx.Response(200, json=SPEC)
    return httpx.Response(404)


@pytest.fixture
def agentcatalog(mongo_settings, tmp_path, monkeypatch, capsys):
    """Runs `agentcatalog ARGS...` and returns (exit code, output)."""
    monkeypatch.setenv("MONGODB_DB", mongo_settings.mongodb_db)
    monkeypatch.setenv("CATALOG_DIR", str(tmp_path / "catalog"))
    monkeypatch.setenv("EVIDENCE_DIR", str(tmp_path / "evidence"))
    get_settings.cache_clear()
    client = httpx.Client(transport=httpx.MockTransport(fake_spec))
    monkeypatch.setattr(cli, "discover_public", functools.partial(discover_public, client=client))
    monkeypatch.setattr(
        cli, "verify_actions", lambda actions, urls: verify_actions(actions, urls, lambda u: [(SPEC_URL, SPEC)])
    )

    def run(*args: str) -> tuple[int, str]:
        monkeypatch.setattr(sys, "argv", ["agentcatalog", *args])
        with pytest.raises(SystemExit) as done:
            cli.main()
        out = capsys.readouterr()
        return int(done.value.code or 0), out.out + out.err

    yield run, tmp_path
    client.close()


def test_discover_verify_and_the_version_commands(agentcatalog):
    run, tmp = agentcatalog
    code, out = run("discover", "https://www.acme.test", "--spec", SPEC_URL)
    assert code == 0, out
    assert "new version 1 (4 actions)" in out
    product = next((tmp / "catalog").iterdir()).name
    assert len(list((tmp / "catalog" / product / "actions").glob("*.json"))) == 4

    code, out = run("verify")
    assert code == 0 and "exact=4" in out and "-> PASS" in out, out
    assert (tmp / "catalog" / product / "verification" / "report.md").is_file()

    code, out = run("discover", "https://www.acme.test", "--spec", SPEC_URL)
    assert code == 0 and "no changes, kept version 1" in out
    code, out = run("import")
    assert code == 0 and "no changes, kept version 1" in out
    code, out = run("versions")
    assert code == 0 and out.startswith("v1 ") and "total=4" in out
    code, out = run("diff", "1", "1")
    assert code == 0 and "added (0)" in out and "changed (0)" in out
    code, out = run("export", "--version", "1")
    assert code == 0 and "exported version 1" in out


def test_a_har_file_adds_private_actions_and_relink_keeps_them(agentcatalog):
    run, tmp = agentcatalog
    assert run("discover", "https://www.acme.test", "--spec", SPEC_URL)[0] == 0
    har = tmp / "app.har"
    har.write_text(json.dumps({"log": {"entries": acme_app()}}))

    code, out = run("discover-private", str(har), "--url", "https://www.acme.test")
    assert code == 0, out
    product = next((tmp / "catalog").iterdir()).name
    catalog = json.loads((tmp / "catalog" / product / "catalog.json").read_text())
    visibilities = {a["visibility"] for a in catalog["actions"]}
    assert "private" in visibilities, catalog["actions"]
    captures = list((tmp / "evidence" / product / "captures").glob("*.json"))
    assert captures and all("fake-session-cookie" not in c.read_text() for c in captures)

    code, out = run("relink")
    assert code == 0 and "rebuilt from captures" in out, out
    code, out = run("verify")
    assert code == 0 and "-> PASS" in out, out


def test_errors_are_short_and_exit_1(agentcatalog):
    run, _ = agentcatalog
    code, out = run("verify", "--product", "nothing")
    assert code == 1 and out.startswith("error: no catalog in")
    code, out = run("diff", "1", "2", "--product", "nothing")
    assert code == 1 and out.startswith("error:")
    code, out = run("discover", "https://www.acme.test", "--spec", "https://docs.acme.test/missing.json")
    assert code == 1 and "error: no public actions found" in out
