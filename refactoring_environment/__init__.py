"""
Refactor Bench OpenEnv environment: a thin layer over the Harbor tasks in
refactor-data/ with pi-style tools and the shared grader.

  environment.RefactorEnvironment   reset / step / state (OpenEnv)
  grading.TaskGrader                the reward (also used by the Harbor verifier)
  tools                             read / write / edit / bash / check / submit
  tasks.Registry                    task discovery
  check                             refactor-check (stdlib only)
"""

from .grading import GradeReport, TaskGrader, grade_task
from .tasks import Registry, Task


def __getattr__(name):
    # openenv's server/client stacks are imported lazily so the grading code
    # (copied into every Harbor verifier) stays light.
    if name == "RefactorEnvironment":
        from .environment import RefactorEnvironment
        return RefactorEnvironment
    if name in ("RefactorAction", "RefactorObservation", "RefactorState"):
        from . import models
        return getattr(models, name)
    if name == "RefactoringEnv":
        from .client import RefactoringEnv
        return RefactoringEnv
    raise AttributeError(name)


__all__ = ["GradeReport", "RefactorAction", "RefactorEnvironment", "RefactorObservation",
           "RefactorState", "RefactoringEnv", "Registry", "Task", "TaskGrader", "grade_task"]
