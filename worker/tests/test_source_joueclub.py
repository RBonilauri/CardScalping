from pathlib import Path

import httpx

from cardscalping.sources.joueclub import LISTING_URL, JoueClubSource, parse_listing

FIXTURE = (Path(__file__).parent / "fixtures" / "joueclub" / "listing.html").read_text(encoding="utf-8")


def by_id(snaps):
    return {s.external_id: s for s in snaps}


def test_parse_listing_reads_all_tiles():
    snaps = parse_listing(FIXTURE)
    assert len(snaps) == 8
    assert all(s.site_id == "joueclub" and s.external_id and s.url.startswith("https://www.joueclub.fr/") for s in snaps)


def test_parse_listing_named_product():
    s = by_id(parse_listing(FIXTURE))["41169971"]
    assert s.title == "POKEMON - BUNDLE - 6 BOOSTERS"
    assert s.url == "https://www.joueclub.fr/pokemon/pokemon-bundle-6-boosters-0196214106154.html"
    assert s.price_cents == 3499
    assert s.available is False  # « Indisponible » Web (le magasin ne compte pas)
    assert s.image_url and s.image_url.endswith("_41169971.jpeg")


def test_parse_listing_web_available_and_missing_price():
    snaps = by_id(parse_listing(FIXTURE))
    assert snaps["41272180"].available is True
    assert snaps["41031476"].price_cents is None
    assert snaps["41031476"].title == "BOOSTER POKÉMON EPÉE & BOUCLIER"


def test_parse_listing_empty_page():
    assert parse_listing("<html><body><p>Maintenance</p></body></html>") == []


async def test_fetch_requests_listing_once():
    calls = []

    def handler(request):
        calls.append(str(request.url))
        return httpx.Response(200, text=FIXTURE)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        snaps = await JoueClubSource().fetch(client)
    assert calls == [LISTING_URL] and len(snaps) == 8


def test_parse_listing_brand_as_category():
    snaps = by_id(parse_listing(FIXTURE))
    assert snaps["41135760"].category == "ASMODEE POKEMON"
    assert snaps["41272180"].category == "LEGO"
