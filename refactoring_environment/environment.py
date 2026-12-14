"""
OpenEnv environment: a thin layer over the Harbor tasks in refactor-data/.

    env = RefactorEnvironment()
    obs = env.reset(task_name="lint-cleanup")        # obs.prompt, obs.tools
    obs = env.step(RefactorAction(tool="bash", args={"command": "git status"}))
    obs = env.step(RefactorAction(tool="submit"))    # obs.done, obs.reward, obs.grade

reset() copies the task repo into a fresh git working copy (commit and tag
`baseline`), exactly what the Harbor image holds at /app. The agent works with
pi-style tools (tools.py). The episode ends on `submit` or when the turn budget
(scenario.yaml max_steps) runs out; either way the workspace is graded by
grading.TaskGrader, the same code the Harbor verifier runs. Intermediate steps
carry no reward.
"""

from __future__ import annotations

import json
import os
import stat
import sys
import tempfile
import uuid
from pathlib import Path
from typing import Any

from openenv.core.env_server import Environment

from . import check as check_mod
from . import tools as T
from .grading import TaskGrader
from .models import RefactorAction, RefactorObservation, RefactorState
from .tasks import Registry, Task
from .workspace import Workspace


class RefactorEnvironment(Environment):
    SUPPORTS_CONCURRENT_SESSIONS = True

    def __init__(self) -> None:
        self._registry = Registry()
        self._task: Task | None = None
        self._ws: Workspace | None = None
        self._aux: tempfile.TemporaryDirectory | None = None
        self._baseline: dict | None = None
        self._state = RefactorState()

    # ── OpenEnv API ─────────────────────────────────────────────────────────
    def reset(self, seed: int | None = None, episode_id: str | None = None,
              task_name: str | None = None, split: str | None = None, **_: Any) -> RefactorObservation:
        """task_name picks a task; otherwise one is drawn from `split` (train/eval/all) with `seed`."""
        self.close()
        if task_name is None:
            names = self._registry.names(None if split in (None, "all") else split)
            if not names:
                raise ValueError(f"no tasks for split {split!r}")
            task_name = names[(seed or 0) % len(names)]
        self._task = self._registry.task(task_name)
        sc = self._task.scenario
        self._ws = Workspace(self._task.repo, git=True)
        self._setup_check()
        self._state = RefactorState(episode_id=episode_id or str(uuid.uuid4()), step_count=0,
                                    task_id=task_name, split=self._task.split,
                                    workspace=str(self._ws.root), max_steps=sc.max_steps)
        return RefactorObservation(task_id=task_name, step=0, max_steps=sc.max_steps,
                                   prompt=self._task.instruction, tools=T.TOOL_SCHEMAS, done=False)

    def step(self, action: RefactorAction, timeout_s: float | None = None, **_: Any) -> RefactorObservation:
        if self._ws is None or self._task is None:
            raise RuntimeError("call reset() first")
        if self._state.done:
            raise RuntimeError("episode is done; call reset()")
        self._state.step_count += 1
        a = action.args or {}
        if action.tool == "submit":
            return self._finish("Submitted.")
        try:
            if action.tool == "read":
                r = T.read(self._ws, str(a["path"]), a.get("offset"), a.get("limit"))
            elif action.tool == "write":
                r = T.write(self._ws, str(a["path"]), str(a["content"]))
            elif action.tool == "edit":
                r = T.edit(self._ws, str(a["path"]), a["edits"])
            elif action.tool == "bash":
                r = T.bash(self._ws, str(a["command"]), a.get("timeout"), env_extra=self._bash_env)
            else:  # check
                res = check_mod.run_checks(self._ws.root, self._baseline)
                r = T.ToolResult(res.render() + "\n", not res.green)
        except KeyError as exc:
            r = T.ToolResult(f"Missing required argument {exc} for tool {action.tool!r}", True)
        if self._state.step_count >= self._state.max_steps:
            return self._finish(r.text + "\n\n[turn budget used up: the workspace was submitted]", r.is_error)
        return RefactorObservation(task_id=self._task.name, output=r.text, is_error=r.is_error,
                                   step=self._state.step_count, max_steps=self._state.max_steps, done=False)

    @property
    def state(self) -> RefactorState:
        return self._state

    def close(self) -> None:
        if self._ws is not None:
            self._ws.destroy()
        if self._aux is not None:
            self._aux.cleanup()
        self._ws = self._aux = None

    # ── internals ───────────────────────────────────────────────────────────
    def _setup_check(self) -> None:
        """Baseline test counts (from the untouched repo) + a `refactor-check`
        command on the agent's PATH, both outside the workspace."""
        self._baseline = check_mod.record_baseline(self._task.repo)
        self._aux = tempfile.TemporaryDirectory(prefix="refenv_aux_")
        aux = Path(self._aux.name)
        (aux / "baseline.json").write_text(json.dumps(self._baseline))
        bin_dir = aux / "bin"
        bin_dir.mkdir()
        exe = bin_dir / "refactor-check"
        exe.write_text(f"#!/bin/sh\nexec \"{sys.executable}\" \"{Path(check_mod.__file__).resolve()}\" \"$@\"\n")
        exe.chmod(exe.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        self._bash_env = {"REFACTOR_CHECK_BASELINE": str(aux / "baseline.json"),
                          "PATH": os.pathsep.join([str(bin_dir), os.environ.get("PATH", "")])}

    def _finish(self, text: str, is_error: bool = False) -> RefactorObservation:
        t = self._task
        with TaskGrader(t.repo, t.scenario, t.q_oracle) as g:
            report = g.grade(self._ws.root)
        self._state.done = True
        self._state.reward = report.reward
        self._state.grade = report.to_dict()
        return RefactorObservation(task_id=t.name, output=text, is_error=is_error,
                                   step=self._state.step_count, max_steps=self._state.max_steps,
                                   done=True, reward=report.reward, grade=report.to_dict())


__all__ = ["RefactorEnvironment"]
