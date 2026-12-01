"""King Jouet — données du listing lues dans le payload Nuxt `__NUXT_DATA__` (voir docs/sites.md)."""
from __future__ import annotations

import json
from typing import Any

import httpx
from selectolax.lexbor import LexborHTMLParser

from ..http import fetch_text
from ..models import ProductSnapshot
from .common import price_to_cents

SITE_ID = "kingjouet"
BASE_URL = "https://www.king-jouet.com"
# Cartes à collectionner, filtre héros Pokémon : 16 produits sur une page.
LISTING_URL = f"{BASE_URL}/jeux-jouets/jeux-societes/cartes-a-collectionner/pokemon/page1.htm"

# Enveloppes devalue / Nuxt : ["Type", index] → la valeur pointée.
_WRAPPERS = {"ShallowReactive", "Reactive", "Ref", "ShallowRef", "EmptyRef", "EmptyShallowRef", "NuxtError", "Date"}


def unflatten_devalue(payload: list[Any]) -> Any:
    """Reconstruit la valeur d'un payload devalue (tableau plat d'indices)."""
    cache: dict[int, Any] = {}

    def resolve(index: int) -> Any:
        if index < 0:  # -1 undefined, -2 trou, -3 NaN… : rien d'utile pour nous
            return None
        if index in cache:
            return cache[index]
        value = payload[index]
        if isinstance(value, list):
            if value and isinstance(value[0], str):
                kind = value[0]
                if kind in _WRAPPERS:
                    result = value[1] if kind == "Date" else resolve(value[1])
                elif kind == "Set":
                    result = [resolve(i) for i in value[1:]]
                elif kind == "Map":
                    result = {resolve(k): resolve(v) for k, v in zip(value[1::2], value[2::2])}
                else:
                    result = None  # type inconnu (BigInt, RegExp…)
                cache[index] = result
                return result
            out: list[Any] = []
            cache[index] = out
            out.extend(resolve(i) for i in value)
            return out
        if isinstance(value, dict):
            obj: dict[str, Any] = {}
            cache[index] = obj
            for key, i in value.items():
                obj[key] = resolve(i)
            return obj
        cache[index] = value
        return value

    return resolve(0)


def _hits(raw: str) -> list[dict[str, Any]]:
    node = LexborHTMLParser(raw).css_first("script#__NUXT_DATA__")
    if node is None:
        return []
    try:
        root = unflatten_devalue(json.loads(node.text()))
        hits = root["pinia"]["search"]["results"]["hits"]
    except (ValueError, KeyError, TypeError, IndexError):
        return []
    return [h for h in hits or [] if isinstance(h, dict)]


def _absolute(url: str | None) -> str | None:
    if not url:
        return None
    return url if url.startswith("http") else BASE_URL + url


def parse_listing(raw: str) -> list[ProductSnapshot]:
    snaps: list[ProductSnapshot] = []
    for hit in _hits(raw):
        ref = str(hit.get("reference") or "").strip()
        url = _absolute(hit.get("link"))
        if not ref or not url:
            continue
        snaps.append(
            ProductSnapshot(
                site_id=SITE_ID,
                external_id=ref,
                title=" ".join(str(hit.get("libelle") or "").split()),
                url=url,
                price_cents=price_to_cents(hit.get("prix")),
                available=hit.get("estDispoWeb") is True,
                image_url=hit.get("imgSrc") or None,
                preorder=hit.get("isPreOrder") is True,
                category=hit.get("licence") or None,
            )
        )
    return snaps


class KingJouetSource:
    id = SITE_ID
    listing_is_complete = True  # 16 produits, une seule page

    async def fetch(self, client: httpx.AsyncClient) -> list[ProductSnapshot]:
        return parse_listing(await fetch_text(client, LISTING_URL))
