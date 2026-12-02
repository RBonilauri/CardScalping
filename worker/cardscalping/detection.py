"""Comparaison des snapshots d'un site à l'état connu → événements NEW / BACK_IN_STOCK."""
from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timedelta

from .filters import matches_priority
from .models import Event, EventType, ProductSnapshot
from .state import StateStore

BACK_IN_STOCK_COOLDOWN = timedelta(minutes=30)


def detect(
    store: StateStore,
    site_id: str,
    snapshots: list[ProductSnapshot],
    now: datetime,
    priority_keywords: Sequence[str],
    mark_absent_unavailable: bool = True,
) -> list[Event]:
    """Les snapshots sont supposés déjà filtrés (scellé TCG uniquement).

    `mark_absent_unavailable` : vrai pour un listing complet (souvent le site masque les ruptures) ;
    faux pour un listing tronqué (ex. 25 dernières nouveautés), où un produit absent est juste sorti de la page.
    """
    if not store.is_seeded(site_id):
        # Amorçage silencieux : on enregistre tout sans alerter.
        for snap in snapshots:
            store.upsert(snap, now)
        store.mark_seeded(site_id)
        return []

    events: list[Event] = []
    seen: set[str] = set()
    for snap in snapshots:
        seen.add(snap.key)
        known = store.get(snap.key)
        event_type: EventType | None = None
        if known is None:
            event_type = EventType.NEW
        elif not known.available and snap.available:
            last = known.last_back_in_stock_alert
            if last is None or now - last >= BACK_IN_STOCK_COOLDOWN:
                event_type = EventType.BACK_IN_STOCK
        store.upsert(snap, now)
        if event_type is EventType.BACK_IN_STOCK:
            store.set_back_in_stock_alert(snap.key, now)
        if event_type is not None:
            events.append(
                Event(
                    type=event_type,
                    site_id=site_id,
                    created_at=now,
                    product=snap,
                    priority=matches_priority(snap.title, priority_keywords),
                )
            )

    if mark_absent_unavailable:
        # Beaucoup de sites masquent les ruptures : un produit absent du listing est indisponible.
        for key in store.keys_for_site(site_id) - seen:
            store.set_available(key, False)
    return events
