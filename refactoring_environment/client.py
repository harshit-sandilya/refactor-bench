"""
WebSocket client for the environment server.

    with RefactoringEnv(base_url="http://localhost:8000").sync() as env:
        r = env.reset(task_name="lint-cleanup")
        print(r.observation.prompt)
        r = env.step(RefactorAction(tool="bash", args={"command": "refactor-check"}))
        r = env.step(RefactorAction(tool="submit"))
        print(r.reward, r.observation.grade)
"""

from openenv.core.client_types import StepResult
from openenv.core.env_client import EnvClient

from .models import RefactorAction, RefactorObservation, RefactorState


class RefactoringEnv(EnvClient[RefactorAction, RefactorObservation, RefactorState]):
    def _step_payload(self, action: RefactorAction) -> dict:
        return action.model_dump(mode="json")

    def _parse_result(self, payload: dict) -> StepResult:
        obs = RefactorObservation.model_validate(
            {"done": payload.get("done", False), "reward": payload.get("reward"),
             **payload.get("observation", {})})
        return StepResult(observation=obs, reward=payload.get("reward"), done=payload.get("done", False))

    def _parse_state(self, payload: dict) -> RefactorState:
        return RefactorState.model_validate(payload)

    def _reset_payload(self, **kwargs) -> dict:
        """task_name, split, seed, episode_id (all optional)."""
        return {k: v for k, v in kwargs.items() if v is not None}
