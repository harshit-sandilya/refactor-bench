"""
grader_id (the keys of scenario.yaml `graders:`) → grader class.
"""

from __future__ import annotations

from ._shell import GraderSpec, Tree
from .types import (
    BaseGrader,
    ComplexityGrader,
    CoverageGrader,
    LintGrader,
    StyleGrader,
    SymbolGrader,
)

GRADER_REGISTRY: dict[str, type[BaseGrader]] = {
    "lint": LintGrader,
    "symbol": SymbolGrader,
    "style": StyleGrader,
    "coverage": CoverageGrader,
    "complexity": ComplexityGrader,
}


def parse_graders(scenario_graders: dict[str, GraderSpec], tree: Tree) -> list[BaseGrader]:
    """Instantiate the scenario's graders on `tree` (each measures its baseline
    on construction), sorted by weight, highest first. Unknown ids raise."""
    graders: list[BaseGrader] = []
    for grader_id, spec in scenario_graders.items():
        if grader_id not in GRADER_REGISTRY:
            raise KeyError(f"Unknown grader {grader_id!r}; valid: {sorted(GRADER_REGISTRY)}")
        graders.append(GRADER_REGISTRY[grader_id](spec=spec, executor=tree, file_handler=tree))
    return sorted(graders, key=lambda g: g.spec.weight, reverse=True)
