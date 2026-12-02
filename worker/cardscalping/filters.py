"""Filtre « produit scellé Pokémon TCG » et détection des mots-clés prioritaires."""
from __future__ import annotations

import re
import tomllib
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def normalize(text: str) -> str:
    """Minuscules, sans accents, ponctuation → espace, espaces compactés."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    no_accents = "".join(c for c in decomposed if not unicodedata.combining(c))
    return _NON_ALNUM.sub(" ", no_accents).strip()


def _contains(norm_text: str, norm_pattern: str) -> bool:
    """Correspondance par mot entier / séquence de mots sur du texte déjà normalisé."""
    return bool(norm_pattern) and f" {norm_pattern} " in f" {norm_text} "


@dataclass(frozen=True)
class FilterRules:
    include: tuple[str, ...]
    exclude: tuple[str, ...]


def load_rules(path: Path) -> FilterRules:
    with open(path, "rb") as f:
        data = tomllib.load(f)
    return FilterRules(
        include=tuple(normalize(p) for p in data.get("include", [])),
        exclude=tuple(normalize(p) for p in data.get("exclude", [])),
    )


def is_sealed_tcg(title: str, rules: FilterRules, category: str | None = None) -> bool:
    """Titre + catégorie éventuelle : « pokemon » quelque part, un motif inclus, aucun exclu."""
    norm = normalize(f"{title} {category or ''}")
    if not _contains(norm, "pokemon"):
        return False
    if any(_contains(norm, p) for p in rules.exclude):
        return False
    return any(_contains(norm, p) for p in rules.include)


def matches_priority(title: str, keywords: Sequence[str]) -> bool:
    norm = normalize(title)
    return any(_contains(norm, normalize(k)) for k in keywords)
