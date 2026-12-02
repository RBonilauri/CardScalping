import httpx
import pytest

from cardscalping.http import BlockedError, SiteError, fetch_text, make_client


def client_returning(status: int, body: str = "ok") -> httpx.AsyncClient:
    transport = httpx.MockTransport(lambda request: httpx.Response(status, text=body))
    return httpx.AsyncClient(transport=transport)


async def test_fetch_text_403_raises_blocked():
    async with client_returning(403) as c:
        with pytest.raises(BlockedError) as exc:
            await fetch_text(c, "https://example.test/")
    assert exc.value.status == 403


async def test_fetch_text_500_raises_site_error():
    async with client_returning(500) as c:
        with pytest.raises(SiteError) as exc:
            await fetch_text(c, "https://example.test/")
    assert not isinstance(exc.value, BlockedError)
    assert exc.value.status == 500


async def test_fetch_text_network_error_raises_site_error():
    def boom(request):
        raise httpx.ConnectError("refusé", request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(boom)) as c:
        with pytest.raises(SiteError):
            await fetch_text(c, "https://example.test/")


async def test_fetch_text_ok():
    async with client_returning(200, "<html>salut</html>") as c:
        assert await fetch_text(c, "https://example.test/") == "<html>salut</html>"


async def test_make_client_headers():
    async with make_client() as c:
        assert "Chrome" in c.headers["User-Agent"]
        assert c.headers["Accept-Language"].startswith("fr-FR")
        assert c.follow_redirects is True
