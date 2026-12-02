import logging
from datetime import datetime, timezone

from cardscalping.firebase_publisher import (
    FirestorePublisher,
    build_push,
    event_document,
    product_document,
)
from cardscalping.models import Event, EventType, ProductSnapshot

NOW = datetime(2026, 12, 2, 10, 0, tzinfo=timezone.utc)


def snap(price=21599, **kw):
    base = dict(
        site_id="kingjouet",
        external_id="123",
        title="Coffret Pokémon ETB",
        url="https://example.test/p/123",
        price_cents=price,
        available=True,
        image_url="https://example.test/i.jpg",
    )
    base.update(kw)
    return ProductSnapshot(**base)


def ev(type_=EventType.NEW, product=None, priority=False, message=None):
    return Event(
        type=type_,
        site_id="kingjouet",
        created_at=NOW,
        product=product,
        priority=priority,
        message=message,
    )


class FakeGateway:
    def __init__(self, fail_on_add=0):
        self.sets, self.adds, self.pushes = [], [], []
        self.fail_on_add = fail_on_add

    async def set_document(self, path, data, merge=False):
        self.sets.append((path, data, merge))

    async def add_document(self, collection, data):
        if self.fail_on_add:
            self.fail_on_add -= 1
            raise RuntimeError("firestore indisponible")
        self.adds.append((collection, data))
        return "auto-id"

    async def send_to_topic(self, topic, notification, data, android_channel):
        self.pushes.append((topic, notification, data, android_channel))


async def test_new_event_writes_product_event_and_push():
    gw = FakeGateway()
    p = snap()
    await FirestorePublisher(gw).publish([ev(product=p, priority=True)])

    path, data, merge = gw.sets[0]
    assert path == "products/kingjouet__123" and merge is True
    assert data["first_seen"] == NOW and data["title"] == "Coffret Pokémon ETB"
    assert gw.adds[0][0] == "events"
    topic, notif, pdata, channel = gw.pushes[0]
    assert topic == "alerts" and channel == "priority"
    assert pdata["url"] == "https://example.test/p/123"
    assert notif["title"] == "Nouveau"


async def test_back_in_stock_has_no_first_seen_and_uses_alerts_channel():
    gw = FakeGateway()
    await FirestorePublisher(gw).publish([ev(EventType.BACK_IN_STOCK, snap())])
    assert "first_seen" not in gw.sets[0][1]
    assert gw.pushes[0][3] == "alerts"
    assert gw.pushes[0][1]["title"] == "Retour en stock"


async def test_site_down_has_no_product_fields():
    gw = FakeGateway()
    e = ev(EventType.SITE_DOWN, message="5 échecs consécutifs")
    await FirestorePublisher(gw).publish([e])
    assert gw.sets == []
    assert "product" not in event_document(e)
    assert product_document(e) is None
    _, notif, data, channel = gw.pushes[0]
    assert channel == "system" and data["url"] == ""
    assert notif["body"] == "5 échecs consécutifs"


async def test_gateway_failure_on_one_event_does_not_block_others(caplog):
    gw = FakeGateway(fail_on_add=1)
    first = ev(product=snap(external_id="1"))
    second = ev(product=snap(external_id="2"))
    with caplog.at_level(logging.ERROR):
        await FirestorePublisher(gw).publish([first, second])
    assert [a[1]["product"]["key"] for a in gw.adds] == ["kingjouet__2"]
    assert len(gw.pushes) == 1
    assert any("firebase" in r.message.lower() for r in caplog.records)


def test_price_none_is_rendered_as_prix_inconnu_in_body():
    notif, _, _ = build_push(ev(product=snap(price=None)))
    assert "prix ?" in notif["body"]


def test_push_data_values_are_all_strings():
    _, data, _ = build_push(ev(product=snap(), priority=True))
    assert all(isinstance(v, str) for v in data.values())
    assert data["priority"] == "true" and data["product_key"] == "kingjouet__123"
