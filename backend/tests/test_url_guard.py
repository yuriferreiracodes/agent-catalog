import httpx
import pytest

from agentcatalog.discovery.url_guard import BlockedURL, UnresolvableHost, check_public_url, guarded_client

DNS = {
    "public.test": ["93.184.216.34"],
    "internal.test": ["10.0.0.5"],
    "mixed.test": ["93.184.216.34", "127.0.0.1"],
    "localhost": ["127.0.0.1", "::1"],
    "127.0.0.1": ["127.0.0.1"],
    "169.254.169.254": ["169.254.169.254"],
    "mongo": ["172.18.0.2"],
}


def fake_resolve(host):
    if host not in DNS:
        raise UnresolvableHost(host)
    return DNS[host]


def test_public_host_is_allowed():
    check_public_url("https://public.test/openapi.json", fake_resolve)


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost:8000/api/health",
        "http://127.0.0.1:27017",
        "http://169.254.169.254/latest/meta-data/",  # cloud metadata
        "http://mongo:27017",  # docker network name
        "https://internal.test/spec.json",
        "https://mixed.test/",  # one bad address is enough
        "file:///etc/passwd",
        "ftp://public.test/spec.json",
        "https:///no-host",
    ],
)
def test_non_public_targets_are_blocked(url):
    with pytest.raises(BlockedURL):
        check_public_url(url, fake_resolve)


def test_redirect_to_a_private_address_is_blocked():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "public.test":
            return httpx.Response(302, headers={"Location": "http://127.0.0.1/admin"})
        return httpx.Response(200, text="secret")

    client = guarded_client("test", resolve=fake_resolve, transport=httpx.MockTransport(handler))
    with pytest.raises(BlockedURL):
        client.get("https://public.test/openapi.json")
