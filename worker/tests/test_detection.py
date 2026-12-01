from datetime import UTC, datetime, timedelta

import pytest

from cardscalping.detection import detect
from cardscalping.models import EventType, ProductSnapshot
from cardscalping.state import StateStore

T0 = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
SITE = "fnac"


def snap(eid: str, available: bool = True, price: int | None = 4999, title: str | None = None):
    return ProductSnapshot(SITE, eid, title or f"Pokémon Booster {eid}", f"https://x/{eid}", price, available)


@pytest.fixture
def store():
    return StateStore(":memory:")


def run(store, snaps, at, keywords=()):
    return detect(store, SITE, snaps, at, list(keywords))


def test_first_pass_is_silent(store):
    snaps = [snap("1"), snap("2"), snap("3")]
    assert run(store, snaps, T0) == []
    assert run(store, snaps, T0 + timedelta(minutes=1)) == []


def test_new_product_emits_new(store):
    run(store, [snap("1"), snap("2"), snap("3")], T0)
    events = run(store, [snap("1"), snap("2"), snap("3"), snap("4")], T0 + timedelta(minutes=1))
    assert [e.type for e in events] == [EventType.NEW]
    assert events[0].product == snap("4")
    assert events[0].created_at == T0 + timedelta(minutes=1)


def test_back_in_stock(store):
    run(store, [snap("1", available=False)], T0)
    events = run(store, [snap("1", available=True)], T0 + timedelta(minutes=1))
    assert [e.type for e in events] == [EventType.BACK_IN_STOCK]


def test_back_in_stock_flicker_suppressed(store):
    m = lambda n: T0 + timedelta(minutes=n)  # noqa: E731
    run(store, [snap("1", available=False)], m(-1))
    timeline = [
        (0, True), (1, False), (2, True), (9, False), (10, True), (30, False), (31, True),
    ]
    types = []
    for minute, avail in timeline:
        types += [(minute, e.type) for e in run(store, [snap("1", available=avail)], m(minute))]
    assert types == [(0, EventType.BACK_IN_STOCK), (31, EventType.BACK_IN_STOCK)]


def test_absent_product_then_back_is_back_in_stock(store):
    run(store, [snap("1"), snap("2")], T0)
    assert run(store, [snap("2")], T0 + timedelta(minutes=1)) == []
    assert store.get(snap("1").key).available is False
    events = run(store, [snap("1"), snap("2")], T0 + timedelta(minutes=2))
    assert [(e.type, e.product.external_id) for e in events] == [(EventType.BACK_IN_STOCK, "1")]


def test_price_change_no_event(store):
    run(store, [snap("1", price=4999)], T0)
    assert run(store, [snap("1", price=5499)], T0 + timedelta(minutes=1)) == []
    assert store.get(snap("1").key).price_cents == 5499


def test_priority_flag(store):
    run(store, [snap("1")], T0)
    new = snap("2", title="Pokémon Display 36 boosters")
    events = run(store, [snap("1"), new], T0 + timedelta(minutes=1), ["display"])
    assert len(events) == 1 and events[0].type is EventType.NEW and events[0].priority is True


def test_truncated_listing_does_not_mark_absent_unavailable(store):
    run(store, [snap("1"), snap("2")], T0)
    detect(store, SITE, [snap("2")], T0 + timedelta(minutes=1), [], mark_absent_unavailable=False)
    assert store.get(snap("1").key).available is True
    events = detect(store, SITE, [snap("1"), snap("2")], T0 + timedelta(minutes=2), [], mark_absent_unavailable=False)
    assert events == []
