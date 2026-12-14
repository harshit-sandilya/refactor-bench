"""
refactoring_environment/environment/graders/lint_grader.py
"""

from __future__ import annotations

import json
import logging
import sys

from .._shell import RunShellParams
from .base import BaseGrader, GradeResult

logger = logging.getLogger(__name__)

_RUFF_OK_EXIT_CODES = {0, 1}


class LintGrader(BaseGrader):
    grader_id = "lint"

    def _compute_metrics(self) -> dict:
        py_files = self._source_files()
        if not py_files:
            return {"count": 0}

        py = sys.executable
        # Scope to rule families the scenarios plant (F/E/W/B). Full
        # default ruff enables pyupgrade (UP*) which is version-noisy and
        # unrelated to the intentional lint-cleanup task design.
        cmd = (
            f'"{py}" -m ruff check --select F,E,W,B --output-format json '
            + " ".join(f'"{f}"' for f in py_files)
        )
        result = self.executor.run(
            RunShellParams(command=cmd, timeout_sec=30, workdir="."),
            # Graders need the full ruff JSON payload — agent-facing 8 KB
            # truncation would corrupt large violation lists mid-object.
            max_output_bytes=None,
        )

        if result.timed_out:
            return {"count": 0, "tool_error": "ruff timed out"}

        if result.return_code not in _RUFF_OK_EXIT_CODES:
            stderr = result.stderr or ""
            logger.warning(
                "ruff exited with code %d — treating as 0 violations.\nstderr: %s",
                result.return_code,
                stderr[:400],
            )
            return {"count": 0, "tool_error": stderr.strip()}

        stdout = result.stdout or ""
        try:
            violations: list[dict] = json.loads(stdout) if stdout.strip() else []
        except json.JSONDecodeError as exc:
            logger.warning("Could not parse ruff JSON output: %s", exc)
            return {"count": 0, "tool_error": str(exc)}

        return {"count": len(violations)}

    def grade(self) -> GradeResult:
        current = self._compute_metrics()

        baseline_count: int = self._baseline.get("count", 0)
        current_count: int = current.get("count", 0)

        # A ruff failure on the current tree yields count 0; scoring that would
        # turn "the linter crashed" into "every violation fixed". No credit.
        score = 0.0 if "tool_error" in current else self._delta_score(
            baseline=float(baseline_count),
            current=float(current_count),
        )
        added = max(0, current_count - baseline_count)

        feedbacks: list[str] = []
        errors: list[str] = []
        tool_errors: list[str] = []

        if "tool_error" in current:
            tool_errors.append(f"[lint] ruff failed: {current['tool_error']}")
        if "tool_error" in self._baseline:
            tool_errors.append(
                f"[lint] ruff failed at baseline: {self._baseline['tool_error']}"
            )

        if baseline_count == 0:
            feedbacks.append("Lint: baseline was already clean (0 violations).")
        else:
            arrow = (
                f"↓{baseline_count - current_count}"
                if current_count < baseline_count
                else (
                    f"↑{current_count - baseline_count}"
                    if current_count > baseline_count
                    else "→0"
                )
            )
            feedbacks.append(
                f"Lint: {baseline_count} → {current_count} violations "
                f"({arrow})  score={score:.2f}"
            )

        if added > 0:
            errors.append(
                f"[lint] regression: {added} new violation(s) introduced vs baseline."
            )

        return GradeResult(
            score=score,
            feedbacks=feedbacks,
            errors=errors,
            tool_errors=tool_errors,
            added_violations=added,
        )

    def _source_files(self) -> list[str]:
        """List non-test Python files relative to the sandbox root.

        Uses ``list_python_files`` so results do not depend on whatever
        ``file_tree`` the agent last viewed via list_directory.
        """
        return self.file_handler.list_python_files(
            exclude_patterns=["test_*.py", "*_test.py", "tests/**", "**/tests/**"]
        )
