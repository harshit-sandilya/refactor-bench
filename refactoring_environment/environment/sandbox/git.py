"""
refactoring_environment/environment/sandbox/git.py

GitHandler
----------
Owns all git operations inside the sandbox.
Every step commits → no untracked/unstaged files ever exist mid-episode.
status() is used internally to guard against empty commits.

Some restricted environments (e.g. sandboxed CI/IDE runners) block creation of
``.git/hooks`` and ``.git/config``.  We therefore fall back to a minimal manual
repo skeleton when ``git init`` fails, then proceed with add/commit as usual.
"""

from __future__ import annotations

from pathlib import Path

from ...models_internal.actions import GitDiffParams, RunShellParams
from ...models_internal.observations import ExecutionContext, GitStatus
from .runner import ShellExecutor

_GIT_ENV = {
    "GIT_AUTHOR_NAME": "refenv",
    "GIT_AUTHOR_EMAIL": "refenv@local",
    "GIT_COMMITTER_NAME": "refenv",
    "GIT_COMMITTER_EMAIL": "refenv@local",
}


class GitHandler:
    def __init__(self, root: Path, executor: ShellExecutor) -> None:
        """
        Initialise a fresh git repo in the sandbox root.
        Stages everything, commits as "reset", tags the commit "reset".
        """
        self._root = root
        self._executor = executor
        self._init_repository()

        sha = self._head_sha()
        if not sha:
            raise RuntimeError(
                f"Git repository initialization failed in {self._root}: "
                "no HEAD commit after reset."
            )
        self._baseline_commit = sha
        self._current_commit = sha

    # ── Public API ────────────────────────────────────────────────────

    def commit(self, step: int) -> str | None:
        """
        Stage all changes and commit as 'step {N}'.
        Returns the new SHA, or None if there was nothing to commit.
        """
        if not self.status().has_changes:
            return None

        add = self._run("git add -A")
        if add.return_code not in (0, None):
            raise RuntimeError(f"git add failed: {add.stderr or add.run_error}")

        commit = self._run(f"git commit -q -m 'step {step}'")
        if commit.return_code not in (0, None):
            raise RuntimeError(
                f"git commit failed: {commit.stderr or commit.run_error}"
            )

        sha = self._head_sha()
        if not sha:
            raise RuntimeError("git commit produced no HEAD SHA")
        self._current_commit = sha
        return sha

    def diff(self, params: GitDiffParams) -> str:
        """
        Diff from the 'reset' tag to HEAD.
        Optionally scoped to specific paths.
        Optionally --stat only.
        """
        stat_flag = "--stat" if params.stat_only else ""
        paths_str = (
            "-- " + " ".join(f"'{p}'" for p in params.paths) if params.paths else ""
        )
        cmd = f"git diff reset HEAD {stat_flag} {paths_str}".strip()
        result = self._run(cmd)
        return result.stdout or ""

    def status(self) -> GitStatus:
        """
        Parse `git status --porcelain` into a GitStatus.
        Since every step commits, this mainly guards the commit() call.
        """
        result = self._run("git status --porcelain")
        staged: list[str] = []
        unstaged: list[str] = []
        untracked: list[str] = []

        for line in (result.stdout or "").splitlines():
            if len(line) < 4:
                continue
            index_flag = line[0]
            worktree_flag = line[1]
            path = line[3:]

            if index_flag == "?" and worktree_flag == "?":
                untracked.append(path)
            else:
                if index_flag not in (" ", "?"):
                    staged.append(path)
                if worktree_flag not in (" ", "?"):
                    unstaged.append(path)

        # diff --stat for the summary line
        stat_result = self._run("git diff --stat HEAD")
        diff_stat = (stat_result.stdout or "").strip() or None

        return GitStatus(
            staged_files=staged,
            unstaged_files=unstaged,
            untracked_files=untracked,
            diff_stat=diff_stat,
        )

    # ── Properties ────────────────────────────────────────────────────

    @property
    def baseline_commit(self) -> str:
        return self._baseline_commit

    @property
    def current_commit(self) -> str:
        return self._current_commit

    # ── Private ───────────────────────────────────────────────────────

    def _init_repository(self) -> None:
        """Create a usable git repo, with a hooks/config-free fallback."""
        init = self._run("git init -q -b main")
        if init.return_code not in (0, None) or not self._git_ready():
            self._ensure_minimal_git_dir()

        if not self._git_ready():
            raise RuntimeError(
                f"Unable to initialize git repository at {self._root}. "
                f"git init error: {init.stderr or init.run_error}"
            )

        add = self._run("git add -A")
        if add.return_code not in (0, None):
            raise RuntimeError(f"git add failed during reset: {add.stderr or add.run_error}")

        commit = self._run("git commit -q -m 'reset'")
        if commit.return_code not in (0, None):
            raise RuntimeError(
                f"git commit failed during reset: {commit.stderr or commit.run_error}"
            )

        tag = self._run("git tag reset")
        if tag.return_code not in (0, None):
            # Non-fatal if tag already exists; fatal if HEAD can't be tagged.
            existing = self._run("git rev-parse reset")
            if existing.return_code not in (0, None):
                raise RuntimeError(
                    f"git tag reset failed: {tag.stderr or tag.run_error}"
                )

    def _ensure_minimal_git_dir(self) -> None:
        """
        Build the minimum ``.git`` layout without ``hooks/`` or ``config``.

        Restricted sandboxes often deny creating those two paths.  Git still
        accepts a repo that has objects/, refs/, info/, and HEAD.
        """
        git_dir = self._root / ".git"
        for rel in ("objects", "refs/heads", "refs/tags", "info"):
            (git_dir / rel).mkdir(parents=True, exist_ok=True)

        head = git_dir / "HEAD"
        if not head.exists() or not head.read_text(encoding="utf-8").strip():
            head.write_text("ref: refs/heads/main\n", encoding="utf-8")

        exclude = git_dir / "info" / "exclude"
        if not exclude.exists():
            exclude.write_text("", encoding="utf-8")

        description = git_dir / "description"
        if not description.exists():
            description.write_text(
                "Refactoring environment sandbox repository\n", encoding="utf-8"
            )

    def _git_ready(self) -> bool:
        """True when this directory is a git work tree we can operate on."""
        head = self._root / ".git" / "HEAD"
        objects = self._root / ".git" / "objects"
        refs = self._root / ".git" / "refs"
        if not (head.is_file() and objects.is_dir() and refs.is_dir()):
            return False
        # Reject parent-repo leakage: status must succeed inside our root.
        probe = self._run("git rev-parse --is-inside-work-tree")
        return (probe.stdout or "").strip() == "true"

    def _run(self, command: str) -> ExecutionContext:
        """Internal git run — never surfaces to agent ExecutionContext."""
        return self._executor.run(
            RunShellParams(command=command, timeout_sec=30, workdir="."),
            env_extra=_GIT_ENV,
        )

    def _head_sha(self) -> str:
        result = self._executor.run(
            RunShellParams(command="git rev-parse HEAD", timeout_sec=10, workdir="."),
            env_extra=_GIT_ENV,
        )
        return (result.stdout or "").strip()

    def __repr__(self) -> str:
        return (
            f"GitHandler("
            f"baseline={self._baseline_commit!r}, "
            f"current={self._current_commit!r})"
        )
