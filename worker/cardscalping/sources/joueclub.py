"""JouéClub — listing HTML rendu côté serveur (voir docs/sites.md)."""
from __future__ import annotations

import re

import httpx
from selectolax.lexbor import LexborHTMLParser as HTMLParser, LexborNode as Node

from ..http import fetch_text
from ..models import ProductSnapshot
from .common import price_to_cents

SITE_ID = "joueclub"
BASE_URL = "https://www.joueclub.fr"
# « ASMODEE POKEMON » = marque de tout le JCC Pokémon ; tri par nouveauté.
LISTING_URL = f"{BASE_URL}/contenu/resultat-de-recherche-produits.html?searchText=asmodee%20pokemon&sortBy=dateAdded.desc"


def _web_available(tile: Node) -> bool:
    for block in tile.css(".product__stockIcon-card"):
        label = block.css_first(".text")
        if label is not None and label.text(strip=True).lower() == "web":
            return block.css_first(".u-color-success") is not None
    return False


def _parse_tile(tile: Node) -> ProductSnapshot | None:
    link = tile.css_first("a.product__title-card")
    ref = tile.css_first(".product__ref-card")
    if link is None or ref is None:
        return None
    external_id = re.sub(r"\D", "", ref.text())
    href = (link.attributes.get("href") or "").strip()
    if not external_id or not href:
        return None
    # Titre = premier nœud texte du lien (le lien contient aussi la marque et la réf).
    title = ""
    child = link.child
    while child is not None:
        if child.tag == "-text" and child.text(strip=True):
            title = " ".join(child.text().split())
            break
        child = child.next
    price = tile.css_first(".main-price .price-value")
    img = tile.css_first(".product__imageLink img")
    brand = tile.css_first(".product__brand-card")
    return ProductSnapshot(
        site_id=SITE_ID,
        external_id=external_id,
        title=title,
        url=href if href.startswith("http") else BASE_URL + href,
        price_cents=price_to_cents(price.text()) if price is not None else None,
        available=_web_available(tile),
        image_url=img.attributes.get("src") if img is not None else None,
        # « ASMODEE POKEMON » = JCC : sert au filtre quand le titre est peu explicite.
        category=brand.text(strip=True) if brand is not None else None,
    )


def parse_listing(raw: str) -> list[ProductSnapshot]:
    tree = HTMLParser(raw)
    snaps = (_parse_tile(t) for t in tree.css(".product-list .product"))
    return [s for s in snaps if s is not None]


class JoueClubSource:
    id = SITE_ID
    listing_is_complete = False  # 25 dernières nouveautés seulement

    async def fetch(self, client: httpx.AsyncClient) -> list[ProductSnapshot]:
        return parse_listing(await fetch_text(client, LISTING_URL))
