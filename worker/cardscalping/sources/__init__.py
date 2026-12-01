"""Protocole commun des sources (un module par site) et registre."""
from __future__ import annotations

from typing import Protocol

import httpx

from ..models import ProductSnapshot


class Source(Protocol):
    id: str  # "fnac", "leclerc:<magasin>"

    async def fetch(self, client: httpx.AsyncClient) -> list[ProductSnapshot]: ...


def _registry() -> list[Source]:
    from .joueclub import JoueClubSource
    from .kingjouet import KingJouetSource

    return [JoueClubSource(), KingJouetSource()]


# Registre des sources actives (ordre de docs/sites.md).
SOURCES: list[Source] = _registry()
