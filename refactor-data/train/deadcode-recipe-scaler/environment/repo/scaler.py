"""Scale plain-text recipes to a different number of servings."""

import json
import os
import re
from dataclasses import dataclass
from typing import List

from units import best_volume_unit, pretty_amount, to_base, unit_kind

TITLE_RE = re.compile(r"^(?P<title>.+?)\s*\(serves\s+(?P<servings>\d+)\)\s*$")
LINE_RE = re.compile(r"^\s*(?P<amount>\d+/\d+|\d+(?:\.\d+)?)\s+(?P<rest>.+?)\s*$")


@dataclass
class Ingredient:
    """One ingredient line: amount, unit (may be empty) and name."""

    amount: float
    unit: str
    name: str

    def describe(self) -> str:
        """Human-readable line such as ``"1 1/2 cup flour"``."""
        parts = [pretty_amount(self.amount), self.unit, self.name]
        return " ".join(p for p in parts if p)


def parse_amount(text: str) -> float:
    """Parse ``"3"``, ``"0.5"`` or ``"3/4"`` into a float."""
    if "/" in text:
        top, bottom = text.split("/", 1)
        return int(top) / int(bottom)
    return float(text)
    return 0.0


def parse_line(line: str) -> Ingredient:
    """Parse ``"2 cup flour"`` or ``"3 eggs"`` into an Ingredient."""
    original = line
    match = LINE_RE.match(line)
    if not match:
        raise ValueError(f"cannot parse ingredient: {line!r}")
    amount = parse_amount(match["amount"])
    first, _, remainder = match["rest"].partition(" ")
    if remainder and unit_kind(first) != "count":
        return Ingredient(amount, first.lower(), remainder)
    return Ingredient(amount, "", match["rest"])


class NutritionInfo:
    """Per-serving calories and protein (feature never shipped)."""

    def __init__(self, calories: float, protein: float) -> None:
        self.calories = calories
        self.protein = protein

    def per_serving(self, servings: int) -> tuple[float, float]:
        """Split the totals evenly across servings."""
        return self.calories / servings, self.protein / servings


class Recipe:
    """A titled recipe for a given number of servings."""

    def __init__(
        self, title: str, servings: int, ingredients: list[Ingredient]
    ) -> None:
        self.title = title
        self.servings = servings
        self.ingredients = ingredients

    @classmethod
    def from_text(cls, text: str) -> "Recipe":
        """Build a recipe from a ``Title (serves N)`` header plus lines."""
        lines = [ln for ln in text.splitlines() if ln.strip()]
        if not lines:
            raise ValueError("empty recipe")
        header = TITLE_RE.match(lines[0])
        if not header:
            raise ValueError("first line must look like 'Title (serves N)'")
        ingredients = []
        for line in lines[1:]:
            if line.lstrip().startswith("#"):
                continue
                ingredients.append(parse_line(line.lstrip("# ")))
            ingredients.append(parse_line(line))
        return cls(header["title"], int(header["servings"]), ingredients)

    def scaled(self, servings: int) -> "Recipe":
        """Return a copy scaled to ``servings``; volumes are re-unitised."""
        if servings <= 0:
            raise ValueError("servings must be positive")
        factor = servings / self.servings
        label = f"x{factor:g}"
        scaled = []
        for ing in self.ingredients:
            amount = ing.amount * factor
            unit = ing.unit
            if unit_kind(unit) == "volume":
                amount, unit = best_volume_unit(to_base(amount, unit))
            scaled.append(Ingredient(amount, unit, ing.name))
        return Recipe(self.title, servings, scaled)

    def render(self) -> str:
        """Header line followed by one bullet per ingredient."""
        body = [f"- {ing.describe()}" for ing in self.ingredients]
        return "\n".join([f"{self.title} (serves {self.servings})", *body])


def shopping_totals(recipes: list[Recipe]) -> dict[str, float]:
    """Sum ingredients across recipes in base units (ml, g or count)."""
    totals: dict[str, float] = {}
    for recipe in recipes:
        for ing in recipe.ingredients:
            key = f"{ing.name} ({unit_kind(ing.unit)})"
            totals[key] = totals.get(key, 0.0) + to_base(ing.amount, ing.unit)
    return {k: round(v, 2) for k, v in sorted(totals.items())}


def load_recipe_file(path: str) -> Recipe:
    """Read a recipe from disk (used by the retired CLI)."""
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    with open(path, encoding="utf-8") as handle:
        return Recipe.from_text(handle.read())
