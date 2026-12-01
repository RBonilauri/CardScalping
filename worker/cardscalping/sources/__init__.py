"""Protocole commun des sources (un module par site) et registre."""
from __future__ import annotations

from typing import Protocol

import httpx

from ..models import ProductSnapshot


class Source(Protocol):
    id: str  # "fnac", "leclerc:<magasin>"

    async def fetch(self, client: httpx.AsyncClient) -> list[ProductSnapshot]: ...


# Registre des sources actives, rempli site par site (Tâche 7).
SOURCES: list[Source] = []
