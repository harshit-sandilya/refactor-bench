"""Behavioural tests for the recipe scaler (read-only)."""

import pytest

import scaler
import units

PANCAKES = """Pancakes (serves 4)
1 1/2 cup flour
# optional:
2 tbsp sugar
2 eggs
300 ml milk
1/2 tsp salt
"""


def test_unit_kind():
    assert units.unit_kind("Cup") == "volume"
    assert units.unit_kind("kg") == "mass"
    assert units.unit_kind("pinch") == "count"


def test_to_base():
    assert units.to_base(2, "tbsp") == 30
    assert units.to_base(0.5, "kg") == 500
    assert units.to_base(3, "") == 3


def test_best_volume_unit_ladder():
    assert units.best_volume_unit(480) == (2.0, "cup")
    assert units.best_volume_unit(2500) == (2.5, "l")
    assert units.best_volume_unit(3) == (3, "ml")


@pytest.mark.parametrize(
    "amount, text",
    [(2.0, "2"), (1.5, "1 1/2"), (0.333, "1/3"), (0.75, "3/4"), (2.26, "2 1/4")],
)
def test_pretty_amount(amount, text):
    assert units.pretty_amount(amount) == text


def test_parse_amount():
    assert scaler.parse_amount("3/4") == 0.75
    assert scaler.parse_amount("2.5") == 2.5


def test_parse_line_with_and_without_unit():
    assert scaler.parse_line("2 Cup flour") == scaler.Ingredient(2.0, "cup", "flour")
    assert scaler.parse_line("3 large eggs") == scaler.Ingredient(3.0, "", "large eggs")


def test_parse_line_rejects_missing_amount():
    with pytest.raises(ValueError):
        scaler.parse_line("some salt")


def test_from_text_skips_comments():
    recipe = scaler.Recipe.from_text(PANCAKES.replace("1 1/2", "1.5"))
    assert recipe.title == "Pancakes"
    assert recipe.servings == 4
    assert [i.name for i in recipe.ingredients] == ["flour", "sugar", "eggs", "milk", "salt"]


def test_from_text_requires_header():
    with pytest.raises(ValueError):
        scaler.Recipe.from_text("1 cup flour\n")
    with pytest.raises(ValueError):
        scaler.Recipe.from_text("   \n")


def test_scaled_doubles_and_reunitises():
    recipe = scaler.Recipe.from_text(PANCAKES.replace("1 1/2", "1.5"))
    big = recipe.scaled(8)
    assert big.servings == 8
    lines = big.render().splitlines()
    assert lines[0] == "Pancakes (serves 8)"
    assert lines[1] == "- 3 cup flour"
    assert lines[2] == "- 4 tbsp sugar"
    assert lines[3] == "- 4 eggs"
    assert lines[4] == "- 2 1/2 cup milk"
    assert lines[5] == "- 1 tsp salt"


def test_scaled_rejects_non_positive():
    recipe = scaler.Recipe.from_text("Tea (serves 1)\n1 cup water\n")
    with pytest.raises(ValueError):
        recipe.scaled(0)


def test_scaled_does_not_mutate_original():
    recipe = scaler.Recipe.from_text("Tea (serves 1)\n1 cup water\n")
    recipe.scaled(3)
    assert recipe.render() == "Tea (serves 1)\n- 1 cup water"


def test_shopping_totals_across_recipes():
    tea = scaler.Recipe.from_text("Tea (serves 1)\n1 cup water\n2 tsp sugar\n")
    cake = scaler.Recipe.from_text("Cake (serves 6)\n200 g sugar\n2 tbsp water\n")
    assert scaler.shopping_totals([tea, cake]) == {
        "sugar (mass)": 200.0,
        "sugar (volume)": 10.0,
        "water (volume)": 270.0,
    }
