from datetime import datetime, timezone

from cardscalping.models import EventType
from cardscalping.send_test_event import send_test_event


class Recorder:
    def __init__(self):
        self.batches = []

    async def publish(self, events):
        self.batches.append(events)


async def test_send_test_event_publishes_one_event():
    rec = Recorder()
    now = datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc)
    await send_test_event(rec, now)
    assert len(rec.batches) == 1 and len(rec.batches[0]) == 1
    event = rec.batches[0][0]
    assert event.type is EventType.NEW
    assert event.created_at == now
    assert event.product is not None
    assert event.product.url.startswith("https://")
    assert "TEST" in event.product.title
