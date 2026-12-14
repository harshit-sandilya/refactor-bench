"""Behavioural tests for the gitlog package (read-only)."""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import gitlog  # noqa: E402
from gitlog.parser import parse_author, parse_numstat  # noqa: E402
from gitlog.stats import top_files  # noqa: E402

LOG = """\
warning: ignored preamble
commit 1111aaa
Author: Ada Lovelace <Ada@Example.com>
Date:   2024-03-01T10:00:00+00:00

    Add tokenizer

    Handles quoted strings.
    Second body line.

12\t3\tsrc/tokenizer.py
4\t0\ttests/test_tokenizer.py

commit 2222bbb
Merge: 1111aaa 0000fff
Author: Grace Hopper <grace@example.com>
Date:   2024-03-02T09:30:00+00:00

    Merge branch 'feature'

commit 3333ccc
Author: Ada Lovelace <ada@example.com>
Date:   2024-03-03T18:45:00+00:00

    Rename module


-\t-\tdocs/logo.png
5\t5\tsrc/{lexer.py => tokenizer.py}
not a stat line
commit 4444ddd
Author: anonymous
Date:   2024-03-04T00:00:00+00:00

"""


@pytest.fixture
def commits():
    return gitlog.parse_log(LOG)


def test_parse_author():
    assert parse_author(" Ada Lovelace <Ada@Example.com> ") == (
        "Ada Lovelace", "ada@example.com")
    assert parse_author(" build bot ") == ("build bot", "")


def test_parse_numstat():
    assert parse_numstat("3\t1\ta.py") == {"path": "a.py", "added": 3, "deleted": 1}
    assert parse_numstat("-\t-\tbin.dat") == {"path": "bin.dat", "added": 0, "deleted": 0}
    assert parse_numstat("old.py => new.py\t") is None
    assert parse_numstat("1\t2\tpkg/{a.py => b.py}") == {
        "path": "b.py", "added": 1, "deleted": 2}
    assert parse_numstat("garbage") is None


def test_commit_count_and_order(commits):
    assert [c["sha"] for c in commits] == ["1111aaa", "2222bbb", "3333ccc", "4444ddd"]


def test_first_commit_record(commits):
    assert commits[0] == {
        "sha": "1111aaa",
        "author": "Ada Lovelace",
        "email": "ada@example.com",
        "date": "2024-03-01T10:00:00+00:00",
        "merge": False,
        "subject": "Add tokenizer",
        "body": "Handles quoted strings.\nSecond body line.",
        "files": [
            {"path": "src/tokenizer.py", "added": 12, "deleted": 3},
            {"path": "tests/test_tokenizer.py", "added": 4, "deleted": 0},
        ],
    }


def test_merge_and_empty_body(commits):
    merge = commits[1]
    assert merge["merge"] is True
    assert merge["subject"] == "Merge branch 'feature'"
    assert merge["body"] == ""
    assert merge["files"] == []


def test_rename_binary_and_noise(commits):
    files = commits[2]["files"]
    assert files == [
        {"path": "docs/logo.png", "added": 0, "deleted": 0},
        {"path": "tokenizer.py", "added": 5, "deleted": 5},
    ]


def test_commit_without_message(commits):
    last = commits[3]
    assert (last["author"], last["email"]) == ("anonymous", "")
    assert last["subject"] == "" and last["body"] == ""


def test_skip_merges():
    shas = [c["sha"] for c in gitlog.parse_log(LOG, skip_merges=True)]
    assert shas == ["1111aaa", "3333ccc", "4444ddd"]


def test_empty_input():
    assert gitlog.parse_log("") == []
    assert gitlog.parse_log("no commits here\n") == []


def test_repeated_parsing_is_independent():
    first = gitlog.parse_log(LOG)
    first[0]["files"].clear()
    assert len(gitlog.parse_log(LOG)[0]["files"]) == 2


def test_author_stats(commits):
    assert gitlog.author_stats(commits) == {
        "ada@example.com": {"commits": 2, "added": 21, "deleted": 8},
        "grace@example.com": {"commits": 1, "added": 0, "deleted": 0},
        "anonymous": {"commits": 1, "added": 0, "deleted": 0},
    }


def test_churn_by_file(commits):
    assert gitlog.churn_by_file(commits) == {
        "src/tokenizer.py": 15, "tests/test_tokenizer.py": 4,
        "docs/logo.png": 0, "tokenizer.py": 10,
    }
    assert gitlog.churn_by_file(commits, include="src/") == {"src/tokenizer.py": 15}


def test_top_files(commits):
    assert top_files(commits) == ["src/tokenizer.py", "tokenizer.py", "tests/test_tokenizer.py"]
    assert top_files(commits, n=1) == ["src/tokenizer.py"]
    assert top_files([]) == []


def test_summary(commits):
    assert gitlog.summary(commits) == "4 commits (1 merges) by 3 authors: +21 -8"
    assert gitlog.summary([]) == "no commits"
