"""
The per-task graders and their weighted sum Q.

Each grader measures its baseline when constructed on the untouched tree and
then scores the current tree against it (0 = no improvement, 1 = every baseline
problem removed). `GraderSet.grade()` runs them all and returns the weighted
quality Q = Σ weight_g · score_g plus everything the reward layer needs
(refactoring_environment.grading turns Q into the reward).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ._shell import ExecutionContext, GraderSpec, RunShellParams, Tree
from .registry import GRADER_REGISTRY, parse_graders
from .types.base import BaseGrader, GradeResult


@dataclass
class QualityReport:
    quality: float                                         # Q = Σ w·score
    scores: dict[str, float] = field(default_factory=dict)  # grader_id → 0..1
    added: dict[str, float] = field(default_factory=dict)   # grader_id → violations above baseline
    feedbacks: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    tool_errors: list[str] = field(default_factory=list)

    @property
    def is_regression(self) -> bool:
        """Some grader counts more problems than the untouched repo had."""
        return any(v > 0 for v in self.added.values())


class GraderSet:
    def __init__(self, graders_spec: dict[str, GraderSpec], tree: Tree) -> None:
        self._graders: list[BaseGrader] = parse_graders(graders_spec, tree)

    @property
    def baseline_metrics(self) -> dict[str, dict]:
        return {g.grader_id: g.baseline_metrics for g in self._graders}

    @property
    def last_metrics(self) -> dict[str, dict]:
        return {g.grader_id: g.last_metrics for g in self._graders}

    def grade(self) -> QualityReport:
        rep = QualityReport(quality=0.0)
        for g in self._graders:
            r: GradeResult = g.grade()
            rep.scores[g.grader_id] = r.score
            rep.quality += g.spec.weight * r.score
            if r.added_violations:
                rep.added[g.grader_id] = float(r.added_violations)
            rep.feedbacks += r.feedbacks
            rep.errors += r.errors
            rep.tool_errors += r.tool_errors
        return rep


__all__ = ["GRADER_REGISTRY", "BaseGrader", "ExecutionContext", "GradeResult", "GraderSet",
           "GraderSpec", "QualityReport", "RunShellParams", "Tree"]
