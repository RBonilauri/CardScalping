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


def test_category_supplies_pokemon_when_title_lacks_it():
    title = "Collection Création de Deck Miaouss-ex"
    assert is_sealed_tcg(title, RULES) is False
    assert is_sealed_tcg(title, RULES, category="Pokemon") is True


def test_category_exclusion_still_applies():
    assert is_sealed_tcg("Classeur à anneaux Pikachu", RULES, category="Pokemon") is False


def test_asmodee_brand_as_category_marks_tcg():
    assert is_sealed_tcg("POKEMON - POKEBALL Q4 01", RULES, category="ASMODEE POKEMON") is True
    assert is_sealed_tcg("POKEMON - POKEBALL Q4 01", RULES) is False
