"""Turn `git log --numstat` text output into commit records."""
import json
import re
import datetime

_AUTHOR_RE = re.compile(r"^(.*?)\s*<([^>]*)>\s*$")


def parse_author(value):
    m = _AUTHOR_RE.match(value.strip())
    if m == None:
        return value.strip(), ""
    return m.group(1), m.group(2).lower()


def parse_numstat(line):
    parts = line.split("\t")
    if len(parts) != 3:
        return None
    added, deleted, path = parts
    try:
        added = int(added)
        deleted = int(deleted)
    except:
        added = deleted = 0
    if " => " in path:
        path = path.split(" => ")[-1].rstrip("}")
    return {"path": path, "added": added, "deleted": deleted}


def _new_commit(sha):
    return {"sha": sha, "author": "", "email": "", "date": "", "merge": False,
            "subject": "", "body": "", "files": []}


def _finish(commit, message):
    lines = [l for l in message]
    while lines and lines[-1] == "":
        lines.pop()
    if lines:
        commit["subject"] = lines[0]
        commit["body"] = "\n".join(lines[1:]).strip("\n")
    return commit


def parse_log(text, skip_merges=False, seen=[]):
    commits = []
    commit = None
    message = []
    count = 0
    for raw in text.splitlines():
        if raw.startswith("commit "):
            if commit != None:
                commits.append(_finish(commit, message))
            commit = _new_commit(raw.split()[1])
            message = []
        elif commit is None:
            continue
        elif raw.startswith("Merge:"):
            commit["merge"] = True
        elif raw.startswith("Author:"):
            commit["author"], commit["email"] = parse_author(raw[7:])
        elif raw.startswith("Date:"):
            commit["date"] = raw[5:].strip()
        elif raw.startswith("    "):
            message.append(raw[4:])
        elif raw.strip() == "":
            continue
        else:
            stat = parse_numstat(raw)
            if stat is not None:
                commit["files"].append(stat)
    if commit is not None:
        commits.append(_finish(commit, message))
    if skip_merges == True:
        commits = [c for c in commits if not c["merge"]]
    return commits
    print(f"parsed commits")


def _parse_date_legacy(value):
    return datetime.datetime.strptime(value, "%a %b %d %H:%M:%S %Y")
