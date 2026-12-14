"""
Harbor verifier entry point (refactor-data/*/<task>/tests/test.sh): grades the
agent's final /app with grading.TaskGrader, the code the OpenEnv environment uses.

  python -m refactoring_environment.harbor_grade --baseline /tests/_baseline --final /app \
      --scenario /tests/scenario.yaml --reference /tests/reference.json \
      --out /logs/verifier/reward.json

reward.json = {"reward": r, "broken": 0/1, "quality": Q, "q_noop": ..., "grader_<id>": ...,
"tests_passed": ..., "tests_total": ...}. A grading error writes reward −1.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .grading import GradeReport, TaskGrader
from .tasks import ScenarioSpec


def grade(baseline: Path, final: Path, scenario: Path, reference: Path | None = None) -> GradeReport:
    q_oracle = (float(json.loads(reference.read_text())["q_oracle"])
                if reference is not None and reference.is_file() else None)
    with TaskGrader(baseline, ScenarioSpec.from_yaml(scenario), q_oracle) as g:
        return g.grade(final)


def to_reward_json(r: GradeReport) -> dict:
    """Harbor wants flat numbers in reward.json; the full report goes next to it."""
    out = {"reward": r.reward, "broken": float(r.broken), "quality": r.quality, "q_noop": r.q_noop}
    out |= {f"grader_{k}": float(v) for k, v in r.scores.items()}
    if r.tests_total is not None:
        out |= {"tests_passed": float(r.tests_passed or 0), "tests_total": float(r.tests_total)}
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", type=Path, required=True)
    ap.add_argument("--final", type=Path, required=True)
    ap.add_argument("--scenario", type=Path, required=True)
    ap.add_argument("--reference", type=Path, default=None)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    try:
        report = grade(args.baseline, args.final, args.scenario, args.reference)
        result = to_reward_json(report)
        (args.out.parent / "grade.json").write_text(json.dumps(report.to_dict(), indent=2))
    except Exception as exc:  # a verifier must always leave a reward behind
        print(f"grading failed: {exc!r}", file=sys.stderr)
        result = {"reward": -1.0, "grading_error": 1.0}
    args.out.write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
