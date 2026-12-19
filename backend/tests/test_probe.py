import httpx
import pytest

from agentcatalog.catalog.invocation import Credentials
from agentcatalog.connections.probe import CurlError, check_api_key, check_session, parse_curl, pick_test_action

from .factories import API_KEY, action, contact_actions

CHROME_CURL = r"""curl 'https://app.acme.test/api/v1/me?x=1' \
  -H 'accept: application/json' \
  -H 'origin: https://app.acme.test' \
  -H 'x-csrf-token: csrf-abc-123' \
  -H 'user-agent: Mozilla/5.0' \
  -b 'sid=session-cookie-1; theme=dark' \
  --compressed"""


def test_parse_chrome_curl_keeps_only_session_data():
    req = parse_curl(CHROME_CURL)
    assert (req.method, req.url) == ("GET", "https://app.acme.test/api/v1/me?x=1")
    assert req.cookies == {"sid": "session-cookie-1", "theme": "dark"}
    assert req.session_headers == {"x-csrf-token": "csrf-abc-123"}
    # the session may be bound to the browser: its User-Agent is sent again
    assert req.context_headers == {
        "accept": "application/json",
        "origin": "https://app.acme.test",
        "user-agent": "Mozilla/5.0",
    }


# Firefox "Copy as cURL (POSIX)" when a cookie has non-ASCII text (fake values)
FIREFOX_CURL = r"""curl 'https://api.acme.test/lists' \
  --compressed \
  -H 'Origin: https://app.acme.test' \
  -H $'Cookie: lang=pt; auth=fake-auth-123; note=Hor\xc3\xa1rio \'x\'; sid=fake-sid-456' \
  -H 'TE: trailers'"""


def test_parse_firefox_ansi_c_quoted_cookie():
    req = parse_curl(FIREFOX_CURL)
    assert req.cookies == {"lang": "pt", "auth": "fake-auth-123", "note": "Horário 'x'", "sid": "fake-sid-456"}
    assert req.context_headers == {"origin": "https://app.acme.test"}


def test_parse_cookie_header_and_body_means_post():
    req = parse_curl("curl https://app.acme.test/x -H 'Cookie: a=1' --data-raw '{}'")
    assert req.method == "POST" and req.cookies == {"a": "1"}


@pytest.mark.parametrize("text", ["wget https://x", "curl -H 'a: b'", "curl 'unclosed"])
def test_parse_errors(text):
    with pytest.raises(CurlError):
        parse_curl(text)


def test_pick_test_action_prefers_who_am_i_without_inputs():
    acts = contact_actions() + [action("list_things", "GET", "/things"), action("account", "GET", "/account")]
    assert pick_test_action(acts).id == "account"
    assert pick_test_action(contact_actions()) is None  # every GET needs an input


def client(status, location=None, anonymous_status=401, content_type="application/json"):
    def handler(request: httpx.Request) -> httpx.Response:
        signed_in = "cookie" in request.headers or "api-key" in request.headers
        handler.requests.append(request)
        headers = {"content-type": content_type} | ({"location": location} if location else {})
        return httpx.Response(status if signed_in else anonymous_status, headers=headers, text="{}")

    handler.requests = []
    return httpx.Client(transport=httpx.MockTransport(handler)), handler


def test_api_key_check_sends_the_key_and_reports_the_result():
    http, handler = client(200)
    creds = Credentials(api_keys={"api-key": "k" * 20})
    result = check_api_key(action("account", "GET", "/account"), [API_KEY], creds, http)
    assert result.ok and result.status_code == 200
    assert handler.requests[0].headers["api-key"] == "k" * 20
    assert result.target == "GET https://api.acme.test/v3/account"  # no secret in the target

    http, _ = client(401)
    result = check_api_key(action("account", "GET", "/account"), [API_KEY], creds, http)
    assert not result.ok and "refused" in result.detail


def test_session_redirect_to_login_is_not_success():
    http, handler = client(302, "https://acme.test/login")
    result = check_session("https://app.acme.test/me?token=t", {"sid": "s"}, {"x-csrf-token": "c"}, http)
    assert not result.ok and "login" in result.detail
    assert handler.requests[0].headers["cookie"] == "sid=s"
    assert result.target == "GET https://app.acme.test/me"  # query string can hold tokens


def test_session_must_return_data_and_fail_without_the_session():
    http, handler = client(200)
    result = check_session("https://app.acme.test/api/me", {"sid": "s"}, {"origin": "https://app.acme.test"}, http)
    assert result.ok
    anonymous = handler.requests[1]
    assert "cookie" not in anonymous.headers and anonymous.headers["origin"] == "https://app.acme.test"


def test_html_page_is_not_a_signed_in_answer():
    # web apps answer 200 with their HTML shell for any path, even with a fake cookie
    http, _ = client(200, content_type="text/html; charset=utf-8", anonymous_status=200)
    result = check_session("https://app.acme.test/anything", {"sid": "fake"}, {}, http)
    assert not result.ok and "HTML" in result.detail


def test_public_request_does_not_prove_a_session():
    http, _ = client(200, anonymous_status=200)
    result = check_session("https://app.acme.test/api/public", {"sid": "s"}, {}, http)
    assert not result.ok and "without signing in" in result.detail


def test_non_ascii_cookie_is_sent_as_utf8():
    http, handler = client(200)
    result = check_session("https://app.acme.test/api/me", {"sid": "s", "note": "Horário"}, {}, http)
    assert result.ok
    assert handler.requests[0].headers.raw[-1] == (b"Cookie", "sid=s; note=Horário".encode())


def test_cookies_set_by_the_signed_in_answer_are_not_sent_anonymously():
    # real apps refresh the session in Set-Cookie; the anonymous request must not carry it
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if "cookie" in request.headers:
            return httpx.Response(200, headers={"set-cookie": "sid=fresh; Path=/"}, json={})
        return httpx.Response(403, json={"error": "auth_required"})

    http = httpx.Client(transport=httpx.MockTransport(handler))
    result = check_session("https://app.acme.test/api/me", {"sid": "s"}, {}, http)
    assert result.ok
    assert "cookie" not in requests[1].headers
    assert not http.cookies  # no session left in the shared client
