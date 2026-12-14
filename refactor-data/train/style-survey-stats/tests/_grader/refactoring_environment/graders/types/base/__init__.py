from __future__ import annotations

from abc import ABC, abstractmethod
from typing import ClassVar

from ..._shell import RunShellParams
from ..._shell import GraderSpec
from ..._shell import Tree as FileHandler
from ..._shell import Tree as ShellExecutor
from .grade_result import GradeResult


class BaseGrader(ABC):
    grader_id: ClassVar[str]

    def __init__(
        self,
        spec: GraderSpec,
        executor: ShellExecutor,
        file_handler: FileHandler,
    ) -> None:
        self.spec = spec
        self.executor = executor
        self.file_handler = file_handler
        self._baseline = self._compute_metrics()
        self._last_metrics: dict = dict(self._baseline)

    def __init_subclass__(cls, **kwargs) -> None:
        """Wrap each subclass's ``_compute_metrics`` so the most recent raw
        metrics are kept on ``self._last_metrics`` (used for state logging)."""
        super().__init_subclass__(**kwargs)
        original = cls.__dict__.get("_compute_metrics")
        if original is None or getattr(original, "__isabstractmethod__", False):
            return

        def _recording(self, *args, _orig=original, **kw):
            metrics = _orig(self, *args, **kw)
            if isinstance(metrics, dict):
                self._last_metrics = dict(metrics)
            return metrics

        _recording.__name__ = original.__name__
        _recording.__doc__ = original.__doc__
        cls._compute_metrics = _recording

    @property
    def baseline_metrics(self) -> dict:
        return dict(self._baseline)

    @property
    def last_metrics(self) -> dict:
        return dict(getattr(self, "_last_metrics", self._baseline))

    # ── Internal — subclasses implement both ──────────────────────────────────

    @abstractmethod
    def _compute_metrics(self) -> dict:
        """
        Run analysis tools against the current sandbox state.
        Called once in __init__ to establish baseline, then again inside grade().
        Has side effects — spawns subprocesses, reads files.
        """

    @abstractmethod
    def grade(self) -> GradeResult:
        """
        Compute current metrics, score delta from self._baseline, return GradeResult.
        This is the only public method — no arguments, no external state needed.
        """

    # ── Shared helpers ────────────────────────────────────────────────────────

    @staticmethod
    def _clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
        return max(lo, min(hi, v))

    @staticmethod
    def _delta_score(baseline: float, current: float) -> float:
        """Signed change of a problem count/cost vs. the untouched repo, in [-1, 1].

        Improvement: the share of the baseline's problems removed, (b - c) / b,
        so removing all of them scores 1 and every removed problem counts.
        Regression: -(c - b) / max(b, REGRESSION_FLOOR), so a new problem costs in
        proportion to how many there were, and one slip on a clean grader costs
        1/REGRESSION_FLOOR of it instead of all of it. Nothing to fix and nothing
        added scores 0: a grader with no baseline problems adds no free points.
        """
        if current <= baseline:
            return 0.0 if baseline <= 0 else (baseline - current) / baseline
        return -min(1.0, (current - baseline) / max(baseline, BaseGrader.REGRESSION_FLOOR))

    REGRESSION_FLOOR = 5.0


__all__ = ["BaseGrader", "GradeResult"]
