"""Client HTTP poli : en-têtes de navigateur courant, erreurs typées pour le suivi de santé."""
from __future__ import annotations

import httpx

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
TIMEOUT_S = 20.0


class SiteError(Exception):
    """Échec de lecture d'un site. `status` = code HTTP s'il y en a un."""

    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


class BlockedError(SiteError):
    """Le site refuse la requête (403, 429)."""

    def __init__(self, status: int, message: str | None = None):
        super().__init__(message or f"bloqué (HTTP {status})", status)


def make_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        headers={
            "User-Agent": USER_AGENT,
            "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.5",
            "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
        },
        timeout=TIMEOUT_S,
        follow_redirects=True,
    )


async def fetch_text(client: httpx.AsyncClient, url: str) -> str:
    try:
        response = await client.get(url)
    except httpx.HTTPError as exc:
        raise SiteError(f"erreur réseau : {exc!r}") from exc
    if response.status_code in (403, 429):
        raise BlockedError(response.status_code)
    if response.status_code >= 400:
        raise SiteError(f"HTTP {response.status_code}", response.status_code)
    return response.text
