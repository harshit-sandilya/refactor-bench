#!/usr/bin/env python3
"""
Generate the Harbor scaffolding of every task in refactor-data/{train,eval}/.

Each task has three hand-written sources; everything else is generated here so
OpenEnv and Harbor can never disagree about a task:

  environment/repo/      the code to refactor (tests/ inside it are read-only)
  solution/files/        reference refactor (files replacing repo files)
  tests/scenario.yaml    graders, weights, invariants, step budget, description

Generated (do not edit by hand; rerun this script):

  instruction.md         task prompt for harnessed agents
  task.toml              Harbor metadata and timeouts
  environment/Dockerfile python 3.11 + the grading toolchain + git + refactor-check; repo → /app
  environment/refactor-check  copy of refactoring_environment/check.py
  solution/solve.sh      oracle: copies solution/files over /app
  tests/test.sh          verifier: grades /app → /logs/verifier/reward.json
  tests/_baseline/       copy of environment/repo (the grader's reference point)
  tests/_grader/         copy of the grading code (refactoring_environment)

  uv run --project refactoring_environment python refactor-data/build.py
"""

from __future__ import annotations

import argparse
import shutil
import sys
import textwrap
from pathlib import Path

import yaml

DATA = Path(__file__).resolve().parent
ROOT = DATA.parent
PKG = ROOT / "refactoring_environment"
SPLITS = {"train": "train", "eval": "test"}  # folder → scenario.yaml split value

# Pinned to the versions the in-process environment grades with, so Harbor and
# OpenEnv scores match exactly.
TOOLCHAIN = [
    "pytest==9.0.2", "pytest-cov==7.1.0", "pytest-json-report==1.5.0",
    "coverage==7.13.5", "ruff==0.15.8", "radon==6.0.1", "pyyaml==6.0.3",
]
# What the verifier needs from refactoring_environment (no openenv/pydantic):
GRADER_PARTS = ["__init__.py", "harbor_grade.py", "grading.py", "workspace.py", "check.py",
                "graders", "tasks"]
CHECK_TOOL = PKG / "check.py"  # → /usr/local/bin/refactor-check in every image
_IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache", ".coverage*", ".ruff_cache")

GRADER_HINTS = {
    "lint": "lint violations (`ruff check --select F,E,W,B .`)",
    "style": "style findings: naming, docstrings, type hints, import grouping, line length",
    "symbol": "dead code: unused imports, functions, variables, unreachable blocks",
    "complexity": "per-function cyclomatic complexity (radon, above 10 is penalised) and "
                  "quadratic patterns such as nested loops or linear searches inside loops",
    "coverage": "the test suite: every test that passes now must still pass",
}


def instruction(spec: dict) -> str:
    graded = "\n".join(
        f"- {GRADER_HINTS.get(g, g)} (weight {float(c.get('weight', 0)):.2f})"
        for g, c in spec.get("graders", {}).items() if float(c.get("weight", 0)) > 0
    )
    rules = []
    for inv in spec.get("invariants", []):
        msg = inv.get("message") or f"{inv.get('type')}: {inv.get('paths')}"
        rules.append(f"- {msg.strip()}")
    rules_text = "\n".join(rules)
    return textwrap.dedent(f"""\
        # {spec['name']}

        The repository in the current directory (`/app` in the task container) needs
        refactoring. It is a git repository: the untouched code is the commit tagged
        `baseline`.

        {{description}}

        ## What is graded

        Your final repository state is compared with the original. The score improves with:

        {{graded}}

        Leaving the code unchanged scores 0 and the reference refactor scores 1.
        Behaviour must be preserved: if any file stops compiling, the test suite cannot
        run, fewer tests pass than before, or a protected file is changed, the score is
        -1, far below leaving the code unchanged.

        ## Rules

        {{rules}}
        - Do not edit anything under `tests/`.

        ## Checking your work

        Run `refactor-check` at any time. It reports whether every file compiles, how many
        tests pass compared with the untouched code, and the lint violations (it does not
        show the score). `git diff baseline` shows everything you changed and
        `git checkout baseline -- <file>` restores a file.

        Budget: {{budget}} tool calls.
        """).replace("{graded}", graded).replace("{rules}", rules_text).replace(
        "{budget}", str(int(spec.get("max_steps", 20)))).replace(
        "{description}", textwrap.fill(" ".join(str(spec.get("description", "")).split()), 88))


def task_toml(slug: str, split_dir: str, spec: dict) -> str:
    keywords = ", ".join(f'"{k}"' for k in ["refactoring", "python", split_dir, *spec.get("graders", {})])
    desc = " ".join(str(spec.get("description", "")).split())[:300].replace('"', "'")
    return textwrap.dedent(f"""\
        schema_version = "1.4"
        artifacts = []

        [task]
        name = "refactor-bench/{slug}"
        version = "1.0.0"
        description = "{desc}"
        authors = []
        keywords = [{keywords}]

        [metadata]
        split = "{split_dir}"
        difficulty = "{spec.get('difficulty', 'medium')}"
        max_steps = {int(spec.get('max_steps', 20))}

        [verifier]
        timeout_sec = 600.0
        collect = []

        [verifier.env]

        [agent]
        timeout_sec = 1800.0

        [environment]
        network_mode = "public"
        build_timeout_sec = 900.0
        os = "linux"
        mcp_servers = []

        [environment.env]

        [solution.env]
        """)


DOCKERFILE = textwrap.dedent(f"""\
    FROM python:3.11-slim
    RUN apt-get update && apt-get install -y --no-install-recommends git curl ca-certificates \\
        && rm -rf /var/lib/apt/lists/*
    RUN pip install --no-cache-dir {' '.join(TOOLCHAIN)}
    COPY refactor-check /usr/local/bin/refactor-check
    WORKDIR /app
    COPY repo/ /app/
    RUN git init -q && git add -A \\
        && git -c user.email=bench@refactor -c user.name=refactor-bench commit -qm baseline \\
        && git tag baseline \\
        && refactor-check --root /app --record-baseline /opt/refactor-check/baseline.json
    """)

DOCKERIGNORE = "**/__pycache__\n**/*.pyc\n**/.pytest_cache\n**/.ruff_cache\n**/.coverage*\n"

SOLVE_SH = textwrap.dedent("""\
    #!/bin/bash
    # Oracle: apply the reference refactor.
    set -euo pipefail
    cp -r /solution/files/. /app/
    """)

TEST_SH = textwrap.dedent("""\
    #!/bin/bash
    # Grade /app against the task baseline with the refactor-bench graders.
    mkdir -p /logs/verifier
    cd /tests && PYTHONPATH=/tests/_grader python -m refactoring_environment.harbor_grade \\
        --baseline /tests/_baseline --final /app --scenario /tests/scenario.yaml \\
        --reference /tests/reference.json --out /logs/verifier/reward.json
    [ -s /logs/verifier/reward.json ] || echo '{"reward": -1.0}' > /logs/verifier/reward.json
    """)


def write(path: Path, text: str, mode: int | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    if mode:
        path.chmod(mode)


def build_task(task: Path, split_dir: str) -> None:
    spec_path = task / "tests" / "scenario.yaml"
    spec = yaml.safe_load(spec_path.read_text())
    if spec.get("slug") != task.name:
        raise SystemExit(f"{task}: scenario slug {spec.get('slug')!r} != folder name")
    if spec.get("split") != SPLITS[split_dir]:
        raise SystemExit(f"{task}: split {spec.get('split')!r} but lives in {split_dir}/")
    for need in ("environment/repo", "solution/files"):
        if not (task / need).is_dir():
            raise SystemExit(f"{task}: missing {need}/")
    write(task / "instruction.md", instruction(spec))
    write(task / "task.toml", task_toml(task.name, split_dir, spec))
    write(task / "environment" / "Dockerfile", DOCKERFILE)
    write(task / "environment" / ".dockerignore", DOCKERIGNORE)
    write(task / "environment" / "refactor-check", CHECK_TOOL.read_text(), 0o755)
    write(task / "solution" / "solve.sh", SOLVE_SH, 0o755)
    write(task / "tests" / "test.sh", TEST_SH, 0o755)
    for gen in ("_baseline", "_grader"):
        shutil.rmtree(task / "tests" / gen, ignore_errors=True)
    shutil.copytree(task / "environment" / "repo", task / "tests" / "_baseline", ignore=_IGNORE)
    dst = task / "tests" / "_grader" / "refactoring_environment"
    dst.mkdir(parents=True)
    for part in GRADER_PARTS:
        src = PKG / part
        if src.is_dir():
            shutil.copytree(src, dst / part, ignore=_IGNORE)
        else:
            shutil.copy2(src, dst / part)


def migrate(old_root: Path, eval_slugs: set[str] | None) -> None:
    """One-off: old refactoring_environment/tasks/<slug>/{repo,solution,scenario.yaml}."""
    for old in sorted(p for p in old_root.iterdir() if (p / "scenario.yaml").is_file()):
        spec = yaml.safe_load((old / "scenario.yaml").read_text())
        split_dir = "eval" if (eval_slugs is None or old.name in eval_slugs) else "train"
        new = DATA / split_dir / old.name
        if new.exists():
            raise SystemExit(f"{new} exists; refusing to overwrite")
        shutil.copytree(old / "repo", new / "environment" / "repo", ignore=_IGNORE)
        shutil.copytree(old / "solution", new / "solution" / "files", ignore=_IGNORE)
        text = (old / "scenario.yaml").read_text()
        old_split = spec.get("split", "train")
        text = text.replace(f"split: {old_split}", f"split: {SPLITS[split_dir]}", 1)
        write(new / "tests" / "scenario.yaml", text)
        print(f"migrated {old.name} → {split_dir}/")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--migrate-from", type=Path, help="old tasks/ dir to convert (one-off)")
    ap.add_argument("--only", nargs="*", help="task slugs to build (default: all)")
    args = ap.parse_args()
    if args.migrate_from:
        migrate(args.migrate_from, None)
    n = 0
    for split_dir in SPLITS:
        root = DATA / split_dir
        if not root.is_dir():
            continue
        for task in sorted(p for p in root.iterdir() if p.is_dir()):
            if args.only and task.name not in args.only:
                continue
            build_task(task, split_dir)
            n += 1
    print(f"built {n} task(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
