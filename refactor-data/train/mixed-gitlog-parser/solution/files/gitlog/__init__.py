"""Parse `git log --numstat` output and compute commit statistics."""

from gitlog.parser import parse_log
from gitlog.stats import author_stats, churn_by_file, summary

__all__ = ["parse_log", "author_stats", "churn_by_file", "summary"]
