"""
A working copy of a task repo in a temp dir.

    ws = Workspace(task.repo)            # copy + `git init`, commit "baseline", tag `baseline`
    ws.run(RunShellParams("pytest -q"))  # command inside the copy (resource-limited)
    ws.changed_paths(task.repo)          # files that differ from the untouched repo

The agent's copy is a real git repository, as in the Harbor image: the agent can
`git diff`, `git diff baseline`, `git checkout -- file` or `git stash` to keep
track of and undo its own work. Grading never trusts git: `changed_paths`
compares files with the untouched task repo.

Graders use the same class (run / read / list_python_files / root), see
graders/_shell.py.
"""

from __future__ import annotations

import filecmp
import fnmatch
import os
import platform
import resource
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from .graders._shell import ExecutionContext, RunShellParams

_8_KB = 8 * 1024
_64_MB = 64 * 1024**2
_1_GB = 1024**3
_IS_LINUX = platform.system() == "Linux"

# Never copied, compared or graded: VCS data and tool caches.
ALWAYS_SKIP = {".git", "__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache",
               ".coverage", ".coverage.xml", ".DS_Store"}
GIT_ENV = {"GIT_AUTHOR_NAME": "refactor-bench", "GIT_AUTHOR_EMAIL": "bench@refactor",
           "GIT_COMMITTER_NAME": "refactor-bench", "GIT_COMMITTER_EMAIL": "bench@refactor",
           "GIT_CONFIG_NOSYSTEM": "1"}


def _skip(name: str) -> bool:
    return name in ALWAYS_SKIP or name.startswith(".coverage.") or name.endswith(".pyc")


def _ignore(_dir: str, names: list[str]) -> list[str]:
    return [n for n in names if _skip(n)]


def tree_files(root: Path) -> dict[str, Path]:
    """{relative posix path: absolute path} of every file under root (caches skipped)."""
    out: dict[str, Path] = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if not _skip(d))
        for f in filenames:
            if not _skip(f):
                p = Path(dirpath) / f
                out[p.relative_to(root).as_posix()] = p
    return out


def changed_paths(original: Path, current: Path) -> set[str]:
    """Paths added, deleted or modified in `current` relative to `original`."""
    a, b = tree_files(original), tree_files(current)
    changed = set(a) ^ set(b)
    changed |= {p for p in set(a) & set(b) if not filecmp.cmp(a[p], b[p], shallow=False)}
    return changed


def _apply_limits() -> None:
    """preexec_fn: CPU, file size and descriptor limits (address space / procs on Linux)."""
    limits = [(resource.RLIMIT_CPU, 120), (resource.RLIMIT_FSIZE, _64_MB), (resource.RLIMIT_NOFILE, 256)]
    if _IS_LINUX:
        limits += [(resource.RLIMIT_AS, _1_GB), (resource.RLIMIT_NPROC, 64)]
    for res, val in limits:
        try:
            resource.setrlimit(res, (val, val))
        except (OSError, ValueError):
            pass


def _truncate(text: str, max_bytes: int | None) -> str | None:
    if not text:
        return None
    if max_bytes is None or len(text.encode()) <= max_bytes:
        return text
    return text.encode()[:max_bytes].decode("utf-8", errors="replace") + f"\n… [truncated to {max_bytes} bytes]"


class Workspace:
    def __init__(self, source: Path, *, git: bool = True, wall_timeout: int = 120) -> None:
        self.source = Path(source).resolve()
        if not self.source.is_dir():
            raise FileNotFoundError(f"no such repo: {self.source}")
        self._tmp = tempfile.TemporaryDirectory(prefix="refenv_")
        self._root = (Path(self._tmp.name) / "repo").resolve()
        shutil.copytree(self.source, self._root, ignore=_ignore)
        self._wall_timeout = wall_timeout
        if git:
            self._git_init()

    # ── grader interface (graders/_shell.Tree) ──────────────────────────────
    @property
    def root(self) -> Path:
        return self._root

    def run(self, params: RunShellParams, env_extra: dict[str, str] | None = None, *,
            max_output_bytes: int | None = _8_KB) -> ExecutionContext:
        """Run a shell command in the workspace with the grading interpreter's
        bin dir first on PATH (python / pytest / ruff / radon resolve to the
        pinned toolchain) and resource limits applied."""
        timeout = min(params.timeout_sec, self._wall_timeout)
        cwd = self._resolve(params.workdir)
        env = {**os.environ, **(env_extra or {}), "PYTHONDONTWRITEBYTECODE": "1",
               "REFENV_PYTHON": sys.executable}
        venv_bin = str(Path(sys.executable).parent)
        env["PATH"] = os.pathsep.join([venv_bin, *[p for p in env.get("PATH", "").split(os.pathsep)
                                                    if p and p != venv_bin]])
        try:
            proc = subprocess.run(params.command, shell=True, capture_output=True, text=True,
                                  cwd=str(cwd), timeout=timeout, preexec_fn=_apply_limits, env=env)
            out, err, rc, timed_out = proc.stdout, proc.stderr, proc.returncode, False
        except subprocess.TimeoutExpired as exc:
            dec = (lambda b: b.decode("utf-8", "replace") if isinstance(b, bytes) else (b or ""))
            out, err, rc, timed_out = dec(exc.stdout), dec(exc.stderr), -1, True
        run_error = (f"Command timed out after {timeout}s" if timed_out
                     else (err or "Command failed") if rc != 0 else None)
        return ExecutionContext(command=params.command, stdout=_truncate(out, max_output_bytes),
                                stderr=_truncate(err, max_output_bytes), return_code=rc,
                                timed_out=timed_out, run_error=run_error)

    def read(self, path: str) -> str:
        return self.path(path).read_text(encoding="utf-8", errors="replace")

    def list_python_files(self, exclude_patterns: list[str] | None = None) -> list[str]:
        """Python files in the tree (caches skipped), minus exclude_patterns; a
        pattern mentioning "test" also drops test files/dirs."""
        files = sorted(p for p in tree_files(self._root) if p.endswith(".py"))
        if not exclude_patterns:
            return files
        drop_tests = any("test" in pat for pat in exclude_patterns)
        out = []
        for f in files:
            if drop_tests and _is_test_path(f):
                continue
            name = Path(f).name
            if any(fnmatch.fnmatch(f, pat) or fnmatch.fnmatch(name, pat)
                   or fnmatch.fnmatch(f, pat.replace("**/", "")) for pat in exclude_patterns):
                continue
            out.append(f)
        return out

    # ── helpers ─────────────────────────────────────────────────────────────
    def path(self, rel: str) -> Path:
        """Absolute path inside the workspace; refuses paths that escape it."""
        p = Path(rel)
        target = (p if p.is_absolute() else self._root / p).resolve()
        if target != self._root and self._root not in target.parents:
            raise PermissionError(f"path {rel!r} is outside the workspace")
        return target

    def _resolve(self, workdir: str) -> Path:
        target = self.path(workdir or ".")
        if not target.is_dir():
            raise NotADirectoryError(f"workdir {workdir!r} does not exist")
        return target

    def _git(self, *args: str) -> ExecutionContext:
        return self.run(RunShellParams(command="git " + " ".join(args), timeout_sec=30), env_extra=GIT_ENV)

    def _git_init(self) -> None:
        for args in (("init", "-q"), ("add", "-A"), ("commit", "-q", "--allow-empty", "-m", "baseline"),
                     ("tag", "baseline")):
            r = self._git(*args)
            if r.return_code != 0:
                raise RuntimeError(f"git {' '.join(args)} failed: {r.stderr or r.run_error}")

    def sync_from(self, tree: Path) -> None:
        """Make this workspace's files equal `tree`'s (caches and .git ignored)."""
        src, dst = tree_files(Path(tree)), tree_files(self._root)
        for rel in set(dst) - set(src):
            dst[rel].unlink()
        for rel, p in src.items():
            out = self._root / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, out)

    def scrub(self) -> None:
        """Remove caches that tools (pytest, coverage, ruff) leave behind."""
        for dirpath, dirnames, filenames in os.walk(self._root):
            for d in [d for d in dirnames if d != ".git" and _skip(d)]:
                shutil.rmtree(Path(dirpath) / d, ignore_errors=True)
            dirnames[:] = [d for d in dirnames if d != ".git" and not _skip(d)]
            for f in filenames:
                if _skip(f):
                    (Path(dirpath) / f).unlink(missing_ok=True)

    def destroy(self) -> None:
        self._tmp.cleanup()

    def __enter__(self) -> Workspace:
        return self

    def __exit__(self, *_) -> None:
        self.destroy()


def _is_test_path(path: str) -> bool:
    parts = path.split("/")
    return (any(p in ("tests", "test") or p.startswith("test") for p in parts[:-1])
            or parts[-1].startswith("test_") or parts[-1].endswith("_test.py"))
