"""Publie un événement NEW fictif, pour tester la chaîne worker → Firebase → téléphone.

Usage : CARDSCALPING_PUBLISHER=firebase CARDSCALPING_FIREBASE_KEY=... python -m cardscalping.send_test_event
"""
from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime

from .models import Event, EventType, ProductSnapshot
from .publisher import Publisher
from .runner import make_publisher


async def send_test_event(publisher: Publisher, now: datetime) -> None:
    product = ProductSnapshot(
        site_id="test",
        external_id=str(int(now.timestamp())),
        title="TEST — Coffret Dresseur d'Élite Pokémon (événement fictif)",
        url="https://www.pokemon.com/fr",
        price_cents=5999,
        available=True,
    )
    await publisher.publish(
        [Event(type=EventType.NEW, site_id="test", created_at=now, product=product, priority=True)]
    )


if __name__ == "__main__":
    asyncio.run(send_test_event(make_publisher(os.environ), datetime.now(UTC)))
