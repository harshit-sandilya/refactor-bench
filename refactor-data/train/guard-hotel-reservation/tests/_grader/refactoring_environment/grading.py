"""
The reward. One function for every consumer: the OpenEnv environment, the Harbor
verifier (harbor_grade.py) and refactor-data/validate.py.

    grader = TaskGrader(task.repo, task.scenario, q_oracle=task.q_oracle)
    report = grader.grade(final_tree)          # any directory: workspace, /app, solution

    broken  = a .py file does not compile, OR the test suite cannot run, OR fewer
              tests pass than in the untouched repo, OR an invariant fails
              (e.g. tests/ edited; computed by comparing files, not git)
    Q       = Σ weight_g · score_g             (graders/; each score_g in [−1, 1]:
                                                the share of the untouched repo's problems
                                                removed, negative in proportion when the
                                                agent adds problems)
    reward  = −1                                          if broken
            = clip((Q − Q_noop) / (Q_oracle − Q_noop), −1, 1)   otherwise

Q_noop is measured on the untouched repo when the grader is built, so
submitting it scores exactly 0; Q_oracle comes from tests/reference.json, so the
reference solution scores 1. Because every grader is signed and proportional,
a change that removes more problems than it adds scores above 0: there is no
flat penalty that could push a correct partial step below doing nothing.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path

from .graders import GraderSet, QualityReport
from .tasks import ScenarioSpec
from .workspace import Workspace, changed_paths

MIN_SPAN = 0.05  # guards the normalisation when Q_oracle ≈ Q_noop


@dataclass
class GradeReport:
    reward: float
    broken: bool
    reasons: list[str] = field(default_factory=list)      # why broken / penalised
    quality: float = 0.0                                  # Q
    q_noop: float = 0.0
    q_oracle: float | None = None
    scores: dict[str, float] = field(default_factory=dict)
    added: dict[str, float] = field(default_factory=dict)  # grader → problems above baseline
    tests_passed: int | None = None
    tests_total: int | None = None
    baseline_tests_passed: int | None = None
    changed_files: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def compile_errors(root: Path) -> list[str]:
    """Python files under root that do not compile (caches and hidden dirs skipped)."""
    bad = []
    for fp in sorted(root.rglob("*.py")):
        rel = fp.relative_to(root)
        if any(p.startswith(".") or p == "__pycache__" for p in rel.parts):
            continue
        try:
            compile(fp.read_text(encoding="utf-8", errors="replace"), str(rel), "exec")
        except (SyntaxError, ValueError):
            bad.append(rel.as_posix())
    return bad


class TaskGrader:
    """Measures the untouched repo once (baselines, Q_noop), then grades trees."""

    def __init__(self, repo: Path, scenario: ScenarioSpec, q_oracle: float | None = None) -> None:
        self.repo = Path(repo).resolve()
        self.scenario = scenario
        self.q_oracle = q_oracle
        self._ws = Workspace(self.repo, git=False)
        self._graders = GraderSet(scenario.graders, self._ws)  # baselines measured here
        base = self._graders.grade()
        self.q_noop = base.quality
        cov = self._graders.baseline_metrics.get("coverage") or {}
        self.baseline_tests = (int(cov.get("passed", 0)), int(cov.get("total", 0))) if cov else None
        self._ws.scrub()

    def grade(self, tree: Path) -> GradeReport:
        tree = Path(tree)
        self._ws.sync_from(tree)
        q: QualityReport = self._graders.grade()
        self._ws.scrub()
        root = self._ws.root
        reasons: list[str] = []

        bad = compile_errors(root)
        if bad:
            reasons.append(f"does not compile: {', '.join(bad[:3])}")
        cov = self._graders.last_metrics.get("coverage") or {}
        base_cov = self._graders.baseline_metrics.get("coverage") or {}
        if base_cov.get("total"):
            if not cov.get("total"):
                reasons.append("the test suite could not run (import/collection error)")
            elif float(cov.get("pass_rate", 0.0)) < float(base_cov.get("pass_rate", 0.0)):
                reasons.append(f"tests regressed: {cov.get('passed')}/{cov.get('total')} pass "
                               f"(before: {base_cov.get('passed')}/{base_cov.get('total')})")
        changed = changed_paths(self.repo, tree)
        reasons += self.scenario.check_invariants(tree, changed)

        broken = bool(reasons)
        if broken:
            reward = -1.0
        else:
            span = (self.q_oracle - self.q_noop) if self.q_oracle is not None else 1.0
            reward = max(-1.0, min(1.0, (q.quality - self.q_noop) / max(span, MIN_SPAN)))

        return GradeReport(
            reward=round(reward, 4), broken=broken, reasons=reasons, quality=round(q.quality, 6),
            q_noop=round(self.q_noop, 6), q_oracle=self.q_oracle, scores=q.scores, added=q.added,
            tests_passed=cov.get("passed"), tests_total=cov.get("total"),
            baseline_tests_passed=base_cov.get("passed"), changed_files=sorted(changed),
        )

    def close(self) -> None:
        self._ws.destroy()

    def __enter__(self) -> TaskGrader:
        return self

    def __exit__(self, *_) -> None:
        self.close()


def grade_task(task, tree: Path) -> GradeReport:
    """Convenience: grade one tree for a tasks.Task."""
    with TaskGrader(task.repo, task.scenario, task.q_oracle) as g:
        return g.grade(tree)
