from pathlib import Path

import httpx

from cardscalping.sources.kingjouet import LISTING_URL, KingJouetSource, parse_listing, unflatten_devalue

FIXTURE = (Path(__file__).parent / "fixtures" / "kingjouet" / "listing.html").read_text(encoding="utf-8")


def by_id(snaps):
    return {s.external_id: s for s in snaps}


def test_unflatten_devalue_resolves_indices_and_wrappers():
    payload = [["ShallowReactive", 1], {"a": 2, "b": 3}, [4, 4], ["Reactive", 5], "x", {"c": 6}, True]
    assert unflatten_devalue(payload) == {"a": ["x", "x"], "b": {"c": True}}


def test_parse_listing_reads_all_hits():
    snaps = parse_listing(FIXTURE)
    assert len(snaps) == 11
    assert all(s.site_id == "kingjouet" and s.url.startswith("https://www.king-jouet.com/jeu-jouet/") for s in snaps)


def test_parse_listing_named_product():
    s = by_id(parse_listing(FIXTURE))["1034925"]
    assert s.title == "Pack 3 boosters - Pokémon ME06"
    assert s.url == "https://www.king-jouet.com/jeu-jouet/jeux-societes/cartes-a-collectionner/ref-1034925-pack-3-boosters-pokemon-me06.htm"
    assert s.price_cents == 1999
    assert s.available is True and s.preorder is False
    assert s.category == "Pokemon"
    assert s.image_url == "https://images.king-jouet.com/6/gu1034925_6.jpg"


def test_parse_listing_unavailable_preorder_and_odd_price():
    snaps = by_id(parse_listing(FIXTURE))
    assert snaps["806551"].available is False
    assert snaps["806551"].price_cents == 1990
    assert snaps["1034927"].preorder is True


def test_parse_listing_without_payload_is_empty():
    assert parse_listing("<html><body>Maintenance</body></html>") == []


async def test_fetch_requests_listing_once():
    calls = []

    def handler(request):
        calls.append(str(request.url))
        return httpx.Response(200, text=FIXTURE)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        snaps = await KingJouetSource().fetch(client)
    assert calls == [LISTING_URL] and len(snaps) == 11
