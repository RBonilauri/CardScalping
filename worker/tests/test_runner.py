import asyncio
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from cardscalping import runner
from cardscalping.filters import load_rules
from cardscalping.health import HealthTracker
from cardscalping.models import Event, EventType, ProductSnapshot
from cardscalping.publisher import ConsolePublisher
from cardscalping.runner import Settings, run_cycle
from cardscalping.state import StateStore

RULES = load_rules(Path(__file__).parent.parent / "config" / "filters.toml")
T0 = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)


def snap(site, eid, title=None, available=True):
    return ProductSnapshot(site, eid, title or f"Pokémon Booster {eid}", f"https://{site}/{eid}", 599, available)


class FakeSource:
    def __init__(self, id, result=None, exc=None, delay=0.0):
        self.id = id
        self.result = result or []
        self.exc = exc
        self.delay = delay
        self.calls = 0

    async def fetch(self, client):
        self.calls += 1
        if self.delay:
            await asyncio.sleep(self.delay)
        if self.exc:
            raise self.exc
        return list(self.result)


class RecordingPublisher:
    def __init__(self):
        self.batches: list[list[Event]] = []

    async def publish(self, events):
        self.batches.append(list(events))


@pytest.fixture
def ctx():
    return StateStore(":memory:"), HealthTracker(), RecordingPublisher()


async def cycle(sources, ctx, now, settings=None):
    store, health, pub = ctx
    return await run_cycle(sources, None, store, health, RULES, pub, settings or Settings([]), now)


async def test_cycle_isolates_failing_source(ctx, monkeypatch):
    monkeypatch.setattr(runner, "SOURCE_TIMEOUT_S", 0.1)
    store, health, pub = ctx
    good = FakeSource("c", [snap("c", "1")])
    sources = [FakeSource("a", exc=RuntimeError("boum")), FakeSource("b", delay=1.0), good]
    await cycle(sources, ctx, T0)  # amorçage de c
    good.result.append(snap("c", "2"))
    events = await cycle(sources, ctx, T0 + timedelta(minutes=1))
    assert [(e.type, e.site_id) for e in events] == [(EventType.NEW, "c")]
    assert health.snapshot("a")["consecutive_failures"] == 2
    assert health.snapshot("b")["consecutive_failures"] == 2
    assert health.snapshot("c")["consecutive_failures"] == 0
    assert pub.batches == [events]  # pas de publish pour un cycle sans événement


async def test_empty_listing_after_non_empty_is_failure(ctx):
    store, health, _ = ctx
    src = FakeSource("a", [snap("a", "1"), snap("a", "2"), snap("a", "3")])
    await cycle([src], ctx, T0)
    src.result = []
    await cycle([src], ctx, T0 + timedelta(minutes=1))
    assert all(store.get(f"a__{i}").available for i in "123")
    assert health.snapshot("a")["consecutive_failures"] == 1


async def test_empty_first_listing_does_not_seed(ctx):
    store, _, _ = ctx
    src = FakeSource("a", [])
    await cycle([src], ctx, T0)
    assert store.is_seeded("a") is False
    src.result = [snap("a", "1"), snap("a", "2")]
    assert await cycle([src], ctx, T0 + timedelta(minutes=1)) == []


async def test_non_tcg_filtered(ctx):
    store, _, _ = ctx
    src = FakeSource("a", [snap("a", "1")])
    await cycle([src], ctx, T0)
    src.result = [snap("a", "1"), snap("a", "p", title="Peluche Pokémon Pikachu 30 cm")]
    assert await cycle([src], ctx, T0 + timedelta(minutes=1)) == []
    assert store.get("a__p") is None


async def test_disabled_site_skipped(ctx):
    a, b = FakeSource("a", [snap("a", "1")]), FakeSource("b", [snap("b", "1")])
    await cycle([a, b], ctx, T0, Settings([], enabled_sites={"a"}))
    assert (a.calls, b.calls) == (1, 0)


async def test_enabled_sites_matches_store_prefix(ctx):
    s = FakeSource("leclerc:creteil", [snap("leclerc:creteil", "1")])
    await cycle([s], ctx, T0, Settings([], enabled_sites={"leclerc"}))
    assert s.calls == 1


async def test_site_down_event_published(ctx):
    _, _, pub = ctx
    src = FakeSource("a", exc=RuntimeError("boum"))
    for i in range(5):
        events = await cycle([src], ctx, T0 + timedelta(minutes=i))
    assert [e.type for e in events] == [EventType.SITE_DOWN]


async def test_backoff_skips_source(ctx):
    from cardscalping.http import BlockedError

    src = FakeSource("a", exc=BlockedError(429))
    await cycle([src], ctx, T0)
    await cycle([src], ctx, T0 + timedelta(seconds=30))
    assert src.calls == 1


async def test_console_publisher_format(capsys):
    p = ProductSnapshot("fnac", "1", "Pokémon Display 36 boosters", "https://fnac/1", 21599, True)
    await ConsolePublisher().publish([Event(EventType.NEW, "fnac", T0, p, priority=True)])
    out = capsys.readouterr().out
    for part in ("NEW", "fnac", "Pokémon Display 36 boosters", "215,99 €", "https://fnac/1", "★"):
        assert part in out


async def test_category_used_by_filter(ctx):
    store, _, _ = ctx
    p = ProductSnapshot("a", "m", "Collection Création de Deck Miaouss-ex", "https://a/m", 1399, True, category="Pokemon")
    src = FakeSource("a", [snap("a", "1")])
    await cycle([src], ctx, T0)
    src.result = [snap("a", "1"), p]
    events = await cycle([src], ctx, T0 + timedelta(minutes=1))
    assert [e.product.external_id for e in events] == ["m"]


def test_registry_has_supported_sources():
    from cardscalping.sources import SOURCES

    assert [s.id for s in SOURCES] == ["joueclub", "kingjouet"]


async def test_truncated_source_pushed_off_product_is_not_back_in_stock(ctx):
    src = FakeSource("a", [snap("a", "1"), snap("a", "2")])
    src.listing_is_complete = False
    await cycle([src], ctx, T0)
    src.result = [snap("a", "2"), snap("a", "3")]  # « 1 » sort de la page tronquée
    await cycle([src], ctx, T0 + timedelta(minutes=1))
    src.result = [snap("a", "1"), snap("a", "2"), snap("a", "3")]
    assert await cycle([src], ctx, T0 + timedelta(minutes=2)) == []


def test_joueclub_listing_declared_truncated():
    from cardscalping.sources.joueclub import JoueClubSource
    from cardscalping.sources.kingjouet import KingJouetSource

    assert JoueClubSource.listing_is_complete is False
    assert KingJouetSource.listing_is_complete is True
