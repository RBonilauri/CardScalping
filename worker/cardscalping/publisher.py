"""Diffusion des événements. Ici : console ; Firestore + FCM dans le plan 2."""
from __future__ import annotations

from typing import Protocol

from .models import Event


class Publisher(Protocol):
    async def publish(self, events: list[Event]) -> None: ...


def _format_price(cents: int | None) -> str:
    if cents is None:
        return "prix ?"
    return f"{cents // 100},{cents % 100:02d} €"


def format_event(event: Event) -> str:
    when = event.created_at.astimezone().strftime("%H:%M:%S")
    head = f"[{when}] {event.type.value} {event.site_id}"
    if event.product is None:
        return f"{head} — {event.message or ''}".rstrip(" —")
    p = event.product
    line = f"{head} — {p.title} — {_format_price(p.price_cents)} — {p.url}"
    return f"{line} ★" if event.priority else line


class ConsolePublisher:
    async def publish(self, events: list[Event]) -> None:
        for event in events:
            print(format_event(event), flush=True)
