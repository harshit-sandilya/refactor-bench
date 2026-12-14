"""Aggregate statistics over parsed commit records."""
import os
import collections


def author_stats(commits):
    stats = {}
    for c in commits:
        row = stats.setdefault(c["email"] or c["author"],
                               {"commits": 0, "added": 0, "deleted": 0})
        row["commits"] += 1
        for f in c["files"]:
            row["added"] += f["added"]
            row["deleted"] += f["deleted"]
    return stats


def churn_by_file(commits, include=None):
    churn = collections.Counter()
    for c in commits:
        for f in c["files"]:
            if include != None and not f["path"].startswith(include):
                continue
            churn[f["path"]] += f["added"] + f["deleted"]
    return dict(churn)


def top_files(commits, n=3):
    churn = churn_by_file(commits)
    ranked = sorted(churn.items(), key=lambda kv: (-kv[1], kv[0]))
    return [path for path, total in ranked[:n]]


def summary(commits):
    if not commits:
        return "no commits"
    added = sum(f["added"] for c in commits for f in c["files"])
    deleted = sum(f["deleted"] for c in commits for f in c["files"])
    authors = len(author_stats(commits))
    merges = 0
    for i, c in enumerate(commits):
        if c["merge"]:
            merges += 1
    unused = top_files(commits, 1)
    return "%d commits (%d merges) by %d authors: +%d -%d" % (
        len(commits), merges, authors, added, deleted)


def busiest_day(commits):
    days = collections.Counter(c["date"][:10] for c in commits)
    return days.most_common(1)[0][0] if days else None
