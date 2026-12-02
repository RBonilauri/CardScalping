"""Publication Firestore + FCM. L'accès réseau est derrière `FirebaseGateway`."""
from __future__ import annotations

import logging
from typing import Protocol

from .models import Event, EventType
from .publisher import _format_price

logger = logging.getLogger(__name__)

CHANNEL_PRIORITY = "priority"
CHANNEL_ALERTS = "alerts"
CHANNEL_SYSTEM = "system"


class FirebaseGateway(Protocol):
    async def set_document(self, path: str, data: dict, merge: bool = False) -> None: ...

    async def add_document(self, collection: str, data: dict) -> str: ...

    async def send_to_topic(
        self,
        topic: str,
        notification: dict,
        data: dict[str, str],
        android_channel: str,
    ) -> None: ...


def product_document(event: Event) -> dict | None:
    p = event.product
    if p is None:
        return None
    doc = {
        "site_id": p.site_id,
        "title": p.title,
        "url": p.url,
        "price_cents": p.price_cents,
        "available": p.available,
        "preorder": p.preorder,
        "image_url": p.image_url,
        "category": p.category,
        "last_change": event.created_at,
    }
    if event.type is EventType.NEW:
        doc["first_seen"] = event.created_at
    return doc


def event_document(event: Event) -> dict:
    doc = {
        "type": event.type.value,
        "site_id": event.site_id,
        "priority": event.priority,
        "created_at": event.created_at,
        "message": event.message,
    }
    p = event.product
    if p is not None:
        doc["product"] = {
            "key": p.key,
            "title": p.title,
            "url": p.url,
            "price_cents": p.price_cents,
            "preorder": p.preorder,
            "image_url": p.image_url,
        }
    return doc


def build_push(event: Event) -> tuple[dict, dict[str, str], str]:
    p = event.product
    if event.type is EventType.SITE_DOWN or p is None:
        channel = CHANNEL_SYSTEM
        notification = {"title": "Site en panne", "body": event.message or event.site_id}
    else:
        channel = CHANNEL_PRIORITY if event.priority else CHANNEL_ALERTS
        title = "Nouveau" if event.type is EventType.NEW else "Retour en stock"
        notification = {
            "title": title,
            "body": f"{p.title} — {_format_price(p.price_cents)}",
        }
    data = {
        "type": event.type.value,
        "site_id": event.site_id,
        "url": p.url if p else "",
        "product_key": p.key if p else "",
        "priority": "true" if event.priority else "false",
    }
    return notification, data, channel


class FirestorePublisher:
    def __init__(self, gateway: FirebaseGateway, topic: str = "alerts") -> None:
        self._gw = gateway
        self._topic = topic

    async def publish(self, events: list[Event]) -> None:
        for event in events:
            try:
                await self._publish_one(event)
            except Exception:
                logger.exception(
                    "Échec de publication Firebase (%s %s)", event.type.value, event.site_id
                )

    async def _publish_one(self, event: Event) -> None:
        product = product_document(event)
        if product is not None:
            await self._gw.set_document(f"products/{event.product.key}", product, merge=True)
        await self._gw.add_document("events", event_document(event))
        notification, data, channel = build_push(event)
        await self._gw.send_to_topic(self._topic, notification, data, channel)
