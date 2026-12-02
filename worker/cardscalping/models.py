"""Modèles de données partagés par les sources, la détection et la publication."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


@dataclass(frozen=True)
class ProductSnapshot:
    """État d'un produit tel que lu sur une page de listing, à un instant donné."""

    site_id: str
    external_id: str
    title: str
    url: str
    price_cents: int | None
    available: bool
    image_url: str | None = None
    preorder: bool = False
    # Catégorie / licence fournie par le site (ex. "Pokemon"), utilisée par le filtre.
    category: str | None = None

    @property
    def key(self) -> str:
        return f"{self.site_id}__{self.external_id}"


class EventType(StrEnum):
    NEW = "NEW"
    BACK_IN_STOCK = "BACK_IN_STOCK"
    SITE_DOWN = "SITE_DOWN"


@dataclass(frozen=True)
class Event:
    type: EventType
    site_id: str
    created_at: datetime  # UTC, avec fuseau
    product: ProductSnapshot | None = None
    priority: bool = False
    message: str | None = None
