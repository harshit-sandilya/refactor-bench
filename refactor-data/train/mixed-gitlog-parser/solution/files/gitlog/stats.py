"""Aggregate statistics over parsed commit records."""

import collections


def author_stats(commits: list[dict]) -> dict[str, dict[str, int]]:
    """Count commits and changed lines per author (e-mail, else name)."""
    stats: dict[str, dict[str, int]] = {}
    for commit in commits:
        key = commit["email"] or commit["author"]
        row = stats.setdefault(key, {"commits": 0, "added": 0, "deleted": 0})
        row["commits"] += 1
        row["added"] += sum(f["added"] for f in commit["files"])
        row["deleted"] += sum(f["deleted"] for f in commit["files"])
    return stats


def churn_by_file(
    commits: list[dict], include: str | None = None
) -> dict[str, int]:
    """Sum added plus deleted lines per path, optionally by path prefix."""
    churn: collections.Counter = collections.Counter()
    for commit in commits:
        for change in commit["files"]:
            if include is None or change["path"].startswith(include):
                churn[change["path"]] += change["added"] + change["deleted"]
    return dict(churn)


def top_files(commits: list[dict], n: int = 3) -> list[str]:
    """Return the ``n`` paths with the most churn, ties by path."""
    churn = churn_by_file(commits)
    ranked = sorted(churn.items(), key=lambda kv: (-kv[1], kv[0]))
    return [path for path, _ in ranked[:n]]


def summary(commits: list[dict]) -> str:
    """Return a one-line summary of commits, merges, authors and lines."""
    if not commits:
        return "no commits"
    per_author = author_stats(commits).values()
    added = sum(row["added"] for row in per_author)
    deleted = sum(row["deleted"] for row in per_author)
    authors = len(per_author)
    merges = sum(1 for c in commits if c["merge"])
    return "%d commits (%d merges) by %d authors: +%d -%d" % (
        len(commits), merges, authors, added, deleted)
