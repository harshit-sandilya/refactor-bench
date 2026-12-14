"""
Wire types of the OpenEnv environment.

    RefactorAction(tool="edit", args={"path": "utils.py", "edits": [...]})
    RefactorObservation: what the tool printed (+ the task prompt and tool list on reset,
                         + the grade when the episode ends)
"""

from __future__ import annotations

from typing import Any, Literal

from openenv.core.env_server import Action, Observation, State
from pydantic import Field

ToolName = Literal["read", "write", "edit", "bash", "check", "submit"]


class RefactorAction(Action):
    tool: ToolName
    args: dict[str, Any] = Field(default_factory=dict)


class RefactorObservation(Observation):
    """`done` / `reward` come from Observation: reward is set only when the
    episode ends (submit or the turn budget), and is the task reward."""

    task_id: str
    output: str = ""                     # the tool's text result
    is_error: bool = False               # the tool call failed (pi's isError)
    step: int = 0                        # tool calls so far
    max_steps: int = 1                   # turn budget (scenario.yaml max_steps)
    prompt: str | None = None            # on reset: the task instruction (instruction.md)
    tools: list[dict] | None = None      # on reset: OpenAI-style tool schemas
    grade: dict[str, Any] | None = None  # when done: grading.GradeReport as a dict


class RefactorState(State):
    task_id: str | None = None
    split: str | None = None
    workspace: str | None = None         # path of the agent's git working copy
    max_steps: int = 0
    done: bool = False
    reward: float | None = None
    grade: dict[str, Any] | None = None


__all__ = ["RefactorAction", "RefactorObservation", "RefactorState", "ToolName"]
