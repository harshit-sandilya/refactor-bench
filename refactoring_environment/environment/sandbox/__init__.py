"""
refactoring_environment/environment/sandbox/__init__.py
"""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import Any

from ...environment.registry import ScenarioSpec
from ...models_internal import RefactorAction, RefactorObservation
from ...models_internal.actions import ActionType, GitDiffParams, RunShellParams
from ...models_internal.observations import (
    CodebaseContext,
    ExecutionContext,
    GitStatus,
    GraderContext,
    RewardContext,
)
from ..graders import GraderDispatcher
from .files import FileHandler
from .filters import make_ignore_fn
from .git import GitHandler, _GIT_ENV
from .runner import ShellExecutor


class SandboxEnv:
    """
    One instance per episode.
    """

    def __init__(
        self,
        repo_root: Path,
        scenario: ScenarioSpec,
        wall_timeout: int = 90,
    ) -> None:
        self.repo_root = Path(repo_root)
        self.scenario = scenario
        self._wall_timeout = wall_timeout

        if not self.repo_root.exists():
            raise FileNotFoundError(f"repo_root does not exist: {self.repo_root}")

        # Copy repo → tmpdir
        self._tmpdir = tempfile.TemporaryDirectory(prefix="refenv_")
        self._root = (Path(self._tmpdir.name) / "repo").resolve()
        shutil.copytree(
            str(self.repo_root),
            str(self._root),
            ignore=make_ignore_fn(self.repo_root),
        )
        self.runner = ShellExecutor(self._root, wall_timeout=wall_timeout)
        self.git_manager = GitHandler(self._root, self.runner)
        self.file_handler = FileHandler(self._root, self.runner)
        self.graders = GraderDispatcher(
            scenario=self.scenario, executor=self.runner, file_handler=self.file_handler
        )
        # Coverage/tooling may leave cache files; scrub so the episode starts clean.
        self._scrub_tool_artifacts()

        self.baseline_metrics: dict[str, Any] = {}
        self.last_metrics: dict[str, Any] = {}
        self.best_metrics: dict[str, Any] = {}
        self.cumulative_penalty: float = 0.0
        self._last_action_signature: str | None = None
        self._noop_streak: int = 0

    def _scrub_tool_artifacts(self) -> None:
        """Remove coverage/pytest caches that graders may drop into the sandbox."""
        for pattern in (".coverage", ".coverage.*", ".pytest_cache", "__pycache__"):
            for path in self._root.glob(pattern):
                if path.is_file():
                    path.unlink(missing_ok=True)
                elif path.is_dir():
                    shutil.rmtree(path, ignore_errors=True)
        # Re-commit only if scrubbing changed the tree after the initial reset commit.
        if self.git_manager.status().has_changes:
            self.git_manager.commit(step=0)
            # Keep baseline aligned with the scrubbed tree.
            self.git_manager._baseline_commit = self.git_manager.current_commit
            self.runner.run(
                RunShellParams(command="git tag -f reset", timeout_sec=10, workdir="."),
                env_extra=_GIT_ENV,
            )

    def get_initial_observation(self) -> tuple[CodebaseContext, GitStatus]:
        return self.file_handler.context, self.git_manager.status()

    def act(
        self,
        action: RefactorAction,
        step: int,
        episode_id: str,
        task_id: str,
        description: str,
    ) -> RefactorObservation:
        """
        Dispatch action → handler → return fully assembled observation.
        edit_file / edit_files / submit also (re)grade.
        Episode ends on submit or when max_steps is exhausted.
        """
        params = action.typed_params
        action_type = action.action_type

        codebase = self.file_handler.context
        execution = ExecutionContext()
        grader = GraderContext()
        reward = RewardContext(cumulative_penalty=self.cumulative_penalty)
        done = False

        if action_type == ActionType.view_file:
            codebase = self.file_handler.view_file(params)
        elif action_type == ActionType.list_directory:
            codebase = self.file_handler.list_dir(params)
        elif action_type == ActionType.search_codebase:
            codebase = self.file_handler.search(params)
        elif action_type == ActionType.git_diff:
            diff_output = self.git_manager.diff(params)
            execution = ExecutionContext(
                command="git diff",
                stdout=diff_output or "(no diff)",
            )
        elif action_type == ActionType.edit_file:
            codebase = self.file_handler.apply_patch(params)
            self.git_manager.commit(step)
            grader, reward = self._grade_and_penalize(step)
        elif action_type == ActionType.edit_files:
            codebase = self.file_handler.apply_patches(params)
            self.git_manager.commit(step)
            grader, reward = self._grade_and_penalize(step)
        elif action_type == ActionType.run_shell:
            execution = self.runner.run(params)
        elif action_type == ActionType.submit:
            grader, reward = self._grade_and_penalize(step)
            done = True

        # End episode when the step budget is exhausted.
        if step >= self.scenario.max_steps:
            done = True
            if not grader.scores and action_type != ActionType.submit:
                grader, reward = self._grade_and_penalize(step)

        remaining = max(0, self.scenario.max_steps - step)

        return RefactorObservation(
            done=done,
            reward=reward.step_score,
            episode_id=episode_id,
            task_id=task_id,
            description=description,
            current_step=step,
            max_steps=self.scenario.max_steps,
            remaining_steps=remaining,
            codebase=codebase,
            execution=execution,
            grader=grader,
            git=self.git_manager.status(),
            reward_context=reward,
        )

    def _grade_and_penalize(self, step: int) -> tuple[GraderContext, RewardContext]:
        """Run graders, apply efficiency, check invariants, update penalties."""
        grader, reward = self.graders.grade(
            step=step, cumulative_penalty=self.cumulative_penalty
        )

        # Efficiency blend: 80% quality + 20% efficiency decay.
        qual = reward.step_score if reward.step_score is not None else 0.0
        max_steps = max(1, self.scenario.max_steps)
        decay = float(self.scenario.eff_config.decay_rate)
        eff = max(0.0, 1.0 - (step / max_steps) * decay)
        reward.step_score = round(max(0.0, min(1.0, 0.8 * qual + 0.2 * eff)), 4)

        # Structural invariants (e.g. tests/ is read-only).
        diff_output = self.git_manager.diff(GitDiffParams())
        invariant_violations = self.scenario.check_invariants(
            str(self._root), diff_output
        )
        if invariant_violations:
            penalty = self.scenario.penalties.test_regression
            self.cumulative_penalty = round(self.cumulative_penalty + penalty, 4)
            grader.errors.extend(invariant_violations)
            grader.penalties.extend(
                [f"invariant:{msg}" for msg in invariant_violations]
            )
            grader.is_regression = True
            reward.step_score = round(max(0.0, (reward.step_score or 0.0) - penalty), 4)
            reward.cumulative_penalty = self.cumulative_penalty

        # Regression penalty from graders (added violations), excluding
        # invariant penalties already applied above.
        if grader.is_regression:
            non_invariant = [
                p for p in grader.penalties if not str(p).startswith("invariant:")
            ]
            if non_invariant:
                penalty = self.scenario.penalties.test_regression
                self.cumulative_penalty = round(self.cumulative_penalty + penalty, 4)
                reward.step_score = round(
                    max(0.0, (reward.step_score or 0.0) - penalty), 4
                )
                reward.cumulative_penalty = self.cumulative_penalty

        # Drop tool caches so they never show up as agent-authored changes.
        for pattern in (".coverage", ".coverage.*"):
            for path in self._root.glob(pattern):
                if path.is_file():
                    path.unlink(missing_ok=True)

        return grader, reward

    # ── Properties ────────────────────────────────────────────────────

    @property
    def root(self) -> Path:
        return self._root

    @property
    def baseline_commit(self) -> str:
        return self.git_manager.baseline_commit

    # ── Lifecycle ────────────────────────────────────────────────────

    def destroy(self) -> None:
        """Clean up the tmpdir. Call this at the start of each reset()."""
        self._tmpdir.cleanup()

    def __enter__(self) -> SandboxEnv:
        return self

    def __exit__(self, *_) -> None:
        self.destroy()
