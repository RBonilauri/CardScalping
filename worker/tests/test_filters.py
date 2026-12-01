from pathlib import Path

import pytest

from cardscalping.filters import is_sealed_tcg, load_rules, matches_priority, normalize

RULES = load_rules(Path(__file__).parent.parent / "config" / "filters.toml")


def test_normalize():
    assert normalize("  Coffret Dresseur d'Élite — EV09 ") == "coffret dresseur d elite ev09"


@pytest.mark.parametrize(
    "title",
    [
        "Pokémon - Coffret Dresseur d'Élite EV09",
        "POKEMON Display 36 boosters Écarlate et Violet",
        "Pokemon JCC : Tripack Aventures Ensemble",
        "Pokémon ETB Flammes Fantasmagoriques",
        "Pokémon - Lot de 3 boosters Écarlate et Violet",
    ],
)
def test_sealed_tcg_accepted(title):
    assert is_sealed_tcg(title, RULES) is True


@pytest.mark.parametrize(
    "title",
    [
        "Peluche Pikachu 30 cm",
        "Pokémon Écarlate - Nintendo Switch",
        "Classeur Pokémon 9 cases",
        "Protège-cartes Pokémon x65",
        "Booster Yu-Gi-Oh",
    ],
)
def test_non_sealed_rejected(title):
    assert is_sealed_tcg(title, RULES) is False


@pytest.mark.parametrize(
    "title, keywords, expected",
    [
        ("Pokémon Display 36 boosters", ["display"], True),
        ("Coffret Dresseur d'Élite", ["ETB", "dresseur d'elite"], True),
        ("Mini tin", ["display"], False),
    ],
)
def test_matches_priority(title, keywords, expected):
    assert matches_priority(title, keywords) is expected
