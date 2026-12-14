"""
The agent's tools, mirroring pi's built-ins (pi-coding-agent 1.5.2:
read / write / edit / bash, same argument names, limits and messages) so a
model sees the same interface in OpenEnv as under pi in Harbor, plus:

  check    refactor-check: compile errors, tests vs. the untouched repo, lint
           violations (never the score). Under pi the same report comes from
           running `refactor-check` in bash.
  submit   end the episode and grade the workspace.

Every tool returns ToolResult(text, is_error). `TOOL_SCHEMAS` is the
OpenAI-style function list to hand to a model.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .graders._shell import RunShellParams
from .workspace import Workspace

MAX_LINES = 2000          # pi DEFAULT_MAX_LINES
MAX_BYTES = 50 * 1024     # pi DEFAULT_MAX_BYTES
BASH_MAX_TIMEOUT = 300    # seconds; pi has no default timeout, the environment caps it


@dataclass
class ToolResult:
    text: str
    is_error: bool = False


def _fmt_size(n: int) -> str:
    return f"{n}B" if n < 1024 else f"{n / 1024:.1f}KB"


# ── read ─────────────────────────────────────────────────────────────────────
def read(ws: Workspace, path: str, offset: int | None = None, limit: int | None = None) -> ToolResult:
    try:
        fp = ws.path(path)
        text = fp.read_text(encoding="utf-8", errors="replace")
    except (OSError, PermissionError) as exc:
        return ToolResult(f"Could not read {path}: {exc.strerror if isinstance(exc, OSError) and exc.strerror else exc}", True)
    lines = text.split("\n")
    if text.endswith("\n"):
        lines = lines[:-1]
    total = len(lines)
    start = max(0, int(offset) - 1) if offset else 0
    if start >= total and total > 0:
        return ToolResult(f"Offset {offset} is beyond end of file ({total} lines total)", True)
    end = total if limit is None else min(start + int(limit), total)
    chosen, size, shown = [], 0, 0
    for ln in lines[start:end]:
        b = len(ln.encode()) + 1
        if shown >= MAX_LINES or size + b > MAX_BYTES:
            break
        chosen.append(ln)
        size += b
        shown += 1
    out = "\n".join(chosen)
    first, last = start + 1, start + shown
    if shown < end - start:                       # truncated by the line/byte limit
        why = "" if shown >= MAX_LINES else f" ({_fmt_size(MAX_BYTES)} limit)"
        out += f"\n\n[Showing lines {first}-{last} of {total}{why}. Use offset={last + 1} to continue.]"
    elif end < total:                             # the caller's limit stopped early
        out += f"\n\n[{total - end} more lines in file. Use offset={end + 1} to continue.]"
    return ToolResult(out)


# ── write ────────────────────────────────────────────────────────────────────
def write(ws: Workspace, path: str, content: str) -> ToolResult:
    try:
        fp = ws.path(path)
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text(content, encoding="utf-8")
    except (OSError, PermissionError) as exc:
        return ToolResult(f"Could not write {path}: {exc}", True)
    return ToolResult(f"Successfully wrote to {path}")


# ── edit ─────────────────────────────────────────────────────────────────────
def edit(ws: Workspace, path: str, edits: list[dict]) -> ToolResult:
    """Exact, unique, non-overlapping replacements, all matched against the original."""
    if not isinstance(edits, list) or not edits:
        return ToolResult("Edit tool input is invalid. edits must contain at least one replacement.", True)
    try:
        fp = ws.path(path)
        original = fp.read_text(encoding="utf-8")
    except (OSError, PermissionError) as exc:
        return ToolResult(f"Could not edit file: {path}. {exc}.", True)
    content = original.replace("\r\n", "\n")
    n = len(edits)
    spans = []
    for i, e in enumerate(edits):
        if not isinstance(e, dict) or "oldText" not in e or "newText" not in e:
            return ToolResult(f"Could not edit file: {path}. edits[{i}] must be an object with oldText and newText.", True)
        old = str(e["oldText"]).replace("\r\n", "\n")
        if not old:
            return ToolResult(f"oldText must not be empty in {path}." if n == 1
                              else f"edits[{i}].oldText must not be empty in {path}.", True)
        count = content.count(old)
        if count == 0:
            return ToolResult(
                f"Could not find the exact text in {path}. The old text must match exactly including all whitespace and newlines."
                if n == 1 else
                f"Could not find edits[{i}] in {path}. The oldText must match exactly including all whitespace and newlines.", True)
        if count > 1:
            return ToolResult(
                f"Found {count} occurrences of the text in {path}. The text must be unique. Please provide more context to make it unique."
                if n == 1 else
                f"Found {count} occurrences of edits[{i}] in {path}. Each oldText must be unique. Please provide more context to make it unique.", True)
        s = content.index(old)
        spans.append((s, s + len(old), str(e["newText"]).replace("\r\n", "\n"), i))
    spans.sort()
    for (a0, a1, _, i), (b0, _, _, j) in zip(spans, spans[1:]):
        if b0 < a1:
            return ToolResult(f"Could not edit file: {path}. edits[{i}] and edits[{j}] overlap; merge them into one edit.", True)
    new = content
    for s, e_, repl, _ in reversed(spans):
        new = new[:s] + repl + new[e_:]
    if new == content:
        return ToolResult(f"No changes made to {path}. The replacement produced identical content." if n == 1
                          else f"No changes made to {path}. The replacements produced identical content.", True)
    fp.write_text(new, encoding="utf-8")
    return ToolResult(f"Successfully replaced {n} block(s) in {path}.")


# ── bash ─────────────────────────────────────────────────────────────────────
def bash(ws: Workspace, command: str, timeout: float | None = None,
         env_extra: dict[str, str] | None = None) -> ToolResult:
    t = int(min(float(timeout), BASH_MAX_TIMEOUT)) if timeout else BASH_MAX_TIMEOUT
    r = ws.run(RunShellParams(command=command, timeout_sec=t), env_extra=env_extra, max_output_bytes=None)
    combined = (r.stdout or "") + (("\n" if r.stdout and r.stderr else "") + (r.stderr or ""))
    lines = combined.split("\n")
    truncated = len(lines) > MAX_LINES or len(combined.encode()) > MAX_BYTES
    if truncated:                                   # pi keeps the tail
        tail = lines[-MAX_LINES:]
        while tail and len("\n".join(tail).encode()) > MAX_BYTES:
            tail = tail[1:]
        combined = f"[output truncated: showing the last {len(tail)} lines]\n" + "\n".join(tail)
    text = combined if combined.strip() else "(no output)"
    if r.timed_out:
        return ToolResult(f"{text}\n\nCommand timed out after {t} seconds", True)
    if r.return_code not in (0, None):
        return ToolResult(f"{text}\n\nCommand exited with code {r.return_code}", True)
    return ToolResult(text)


# ── schemas ──────────────────────────────────────────────────────────────────
def _fn(name: str, description: str, properties: dict, required: list[str]) -> dict:
    return {"type": "function", "function": {"name": name, "description": description, "parameters": {
        "type": "object", "properties": properties, "required": required}}}


TOOL_SCHEMAS: list[dict] = [
    _fn("read", f"Read the contents of a file. Output is truncated to {MAX_LINES} lines or {MAX_BYTES // 1024}KB "
        "(whichever is hit first). Use offset/limit for large files. When you need the full file, continue with "
        "offset until complete.",
        {"path": {"type": "string", "description": "Path to the file to read (relative or absolute)"},
         "offset": {"type": "number", "description": "Line number to start reading from (1-indexed)"},
         "limit": {"type": "number", "description": "Maximum number of lines to read"}}, ["path"]),
    _fn("write", "Write content to a file. Creates the file if it doesn't exist, overwrites if it does. "
        "Automatically creates parent directories.",
        {"path": {"type": "string", "description": "Path to the file to write (relative or absolute)"},
         "content": {"type": "string", "description": "Content to write to the file"}}, ["path", "content"]),
    _fn("edit", "Edit a single file using exact text replacement. Every edits[].oldText must match a unique, "
        "non-overlapping region of the original file. If two changes affect the same block or nearby lines, merge "
        "them into one edit instead of emitting overlapping edits. Do not include large unchanged regions just to "
        "connect distant changes.",
        {"path": {"type": "string", "description": "Path to the file to edit (relative or absolute)"},
         "edits": {"type": "array", "description": "One or more targeted replacements. Each edit is matched against "
                   "the original file, not incrementally.",
                   "items": {"type": "object", "properties": {
                       "oldText": {"type": "string", "description": "Exact text for one targeted replacement. It must "
                                   "be unique in the original file and must not overlap with any other edits[].oldText."},
                       "newText": {"type": "string", "description": "Replacement text for this targeted edit."}},
                       "required": ["oldText", "newText"]}}}, ["path", "edits"]),
    _fn("bash", f"Execute a bash command in the repository (a git repository; the untouched code is tagged "
        f"`baseline`). Returns stdout and stderr, truncated to the last {MAX_LINES} lines or {MAX_BYTES // 1024}KB. "
        "Optionally provide a timeout in seconds.",
        {"command": {"type": "string", "description": "Shell command to execute"},
         "timeout": {"type": "number", "description": "Timeout in seconds (optional)"}}, ["command"]),
    _fn("check", "Run refactor-check: whether every file compiles, how many tests pass compared with the untouched "
        "repo, and the lint violations. Same output as `refactor-check` in bash.", {}, []),
    _fn("submit", "Finish: your current files are graded and the episode ends.", {}, []),
]

TOOL_NAMES = [t["function"]["name"] for t in TOOL_SCHEMAS]
