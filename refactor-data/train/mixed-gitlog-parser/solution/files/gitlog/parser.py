"""Turn `git log --numstat` text output into commit records."""

import re

_AUTHOR_RE = re.compile(r"^(.*?)\s*<([^>]*)>\s*$")


def parse_author(value: str) -> tuple[str, str]:
    """Split an ``Author:`` value into name and lower-cased e-mail.

    Values without an ``<email>`` part return an empty e-mail.
    """
    match = _AUTHOR_RE.match(value.strip())
    if match is None:
        return value.strip(), ""
    return match.group(1), match.group(2).lower()


def parse_numstat(line: str) -> dict | None:
    """Parse one ``added<TAB>deleted<TAB>path`` line.

    Binary files ("-") count as zero lines and renames keep the new path.

    Returns:
        A ``{path, added, deleted}`` dict, or None if the line is no stat.
    """
    parts = line.split("\t")
    if len(parts) != 3:
        return None
    added, deleted, path = parts
    try:
        added = int(added)
        deleted = int(deleted)
    except ValueError:
        added = deleted = 0
    if " => " in path:
        path = path.split(" => ")[-1].rstrip("}")
    return {"path": path, "added": added, "deleted": deleted}


def _new_commit(sha: str) -> dict:
    """Return an empty commit record for ``sha``."""
    return {"sha": sha, "author": "", "email": "", "date": "", "merge": False,
            "subject": "", "body": "", "files": []}


def _finish(commit: dict, message: list[str]) -> dict:
    """Store subject and body from the collected message lines."""
    lines = list(message)
    while lines and lines[-1] == "":
        lines.pop()
    if lines:
        commit["subject"] = lines[0]
        commit["body"] = "\n".join(lines[1:]).strip("\n")
    return commit


def _apply_line(commit: dict, message: list[str], raw: str) -> None:
    """Fold one non-``commit`` line of the log into the current commit."""
    if raw.startswith("Merge:"):
        commit["merge"] = True
    elif raw.startswith("Author:"):
        commit["author"], commit["email"] = parse_author(raw[7:])
    elif raw.startswith("Date:"):
        commit["date"] = raw[5:].strip()
    elif raw.startswith("    "):
        message.append(raw[4:])
    elif raw.strip():
        stat = parse_numstat(raw)
        if stat is not None:
            commit["files"].append(stat)


def parse_log(text: str, skip_merges: bool = False) -> list[dict]:
    """Parse the full text of ``git log --numstat`` into commit records.

    Args:
        text: the raw log output; lines before the first commit are ignored.
        skip_merges: drop merge commits from the result.

    Returns:
        One dict per commit, in log order.
    """
    commits = []
    commit = None
    message: list[str] = []
    for raw in text.splitlines():
        if raw.startswith("commit "):
            if commit is not None:
                commits.append(_finish(commit, message))
            commit = _new_commit(raw.split()[1])
            message = []
        elif commit is not None:
            _apply_line(commit, message, raw)
    if commit is not None:
        commits.append(_finish(commit, message))
    if skip_merges:
        commits = [c for c in commits if not c["merge"]]
    return commits
