"""The tools behave like pi's (pi-coding-agent 1.5.2) read / write / edit / bash."""

from __future__ import annotations

import pytest

from refactoring_environment import tools as T
from refactoring_environment.workspace import Workspace


@pytest.fixture
def ws(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    (src / "a.py").write_text("".join(f"line {i}\n" for i in range(1, 11)))
    (src / "dup.py").write_text("x = 1\nx = 1\n")
    w = Workspace(src, git=True)
    yield w
    w.destroy()


def test_read_whole_and_ranges(ws):
    assert T.read(ws, "a.py").text.splitlines()[0] == "line 1"
    r = T.read(ws, "a.py", offset=3, limit=2)
    assert r.text.startswith("line 3\nline 4\n\n[6 more lines in file. Use offset=5 to continue.]")
    assert T.read(ws, "a.py", offset=50).is_error
    assert T.read(ws, "missing.py").is_error


def test_read_truncates_like_pi(ws):
    T.write(ws, "big.txt", "".join(f"{i}\n" for i in range(T.MAX_LINES + 5)))
    r = T.read(ws, "big.txt")
    assert f"[Showing lines 1-{T.MAX_LINES} of {T.MAX_LINES + 5}. Use offset={T.MAX_LINES + 1} to continue.]" in r.text


def test_write_creates_dirs(ws):
    assert T.write(ws, "pkg/sub/m.py", "y = 2\n").text == "Successfully wrote to pkg/sub/m.py"
    assert (ws.root / "pkg/sub/m.py").read_text() == "y = 2\n"


def test_edit_semantics(ws):
    ok = T.edit(ws, "a.py", [{"oldText": "line 2\n", "newText": "LINE 2\n"},
                             {"oldText": "line 9\n", "newText": ""}])
    assert ok.text == "Successfully replaced 2 block(s) in a.py." and not ok.is_error
    body = (ws.root / "a.py").read_text()
    assert "LINE 2" in body and "line 9" not in body
    assert "Could not find the exact text" in T.edit(ws, "a.py", [{"oldText": "nope", "newText": "x"}]).text
    assert "Found 2 occurrences" in T.edit(ws, "dup.py", [{"oldText": "x = 1\n", "newText": "y\n"}]).text
    assert "overlap" in T.edit(ws, "a.py", [{"oldText": "line 3\nline 4", "newText": "a"},
                                            {"oldText": "line 4\nline 5", "newText": "b"}]).text
    assert T.edit(ws, "a.py", []).is_error
    assert "No changes made" in T.edit(ws, "a.py", [{"oldText": "line 3", "newText": "line 3"}]).text


def test_paths_cannot_escape(ws):
    assert T.read(ws, "../../etc/passwd").is_error
    assert T.write(ws, "/etc/evil", "x").is_error


def test_bash_output_and_errors(ws):
    assert T.bash(ws, "echo hi").text == "hi\n"
    assert T.bash(ws, "true").text == "(no output)"
    r = T.bash(ws, "echo oops >&2; exit 3")
    assert r.is_error and r.text.endswith("Command exited with code 3") and "oops" in r.text
    r = T.bash(ws, "sleep 5", timeout=1)
    assert r.is_error and "timed out after 1 seconds" in r.text


def test_workspace_is_git_repo_with_baseline_tag(ws):
    r = T.bash(ws, "git log --format=%s -1 baseline && git status --porcelain")
    assert r.text.strip() == "baseline"
    T.write(ws, "a.py", "changed\n")
    assert "a.py" in T.bash(ws, "git diff --stat baseline").text
    T.bash(ws, "git checkout -- a.py")                      # the agent can undo with git
    assert (ws.root / "a.py").read_text().startswith("line 1")


def test_schemas_match_tool_names():
    assert T.TOOL_NAMES == ["read", "write", "edit", "bash", "check", "submit"]
    edit = next(t for t in T.TOOL_SCHEMAS if t["function"]["name"] == "edit")["function"]["parameters"]
    assert edit["properties"]["edits"]["items"]["required"] == ["oldText", "newText"]
