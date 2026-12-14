"""Behavioural tests for the depsolve package (read-only)."""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import depsolve  # noqa: E402
from depsolve.graph import CycleError, build_graph  # noqa: E402
from depsolve.pins import best_match, parse_version, pin_to_string  # noqa: E402

INDEX = {
    "app": ["1.0.0"],
    "web": ["2.0", "2.4.1", "3.0"],
    "orm": ["1.2", "1.10", "2.0"],
    "log": ["0.9", "1.0", "1.1"],
}
REQS = {
    "App": ["web>=2.0,<3", "orm", "log"],
    "web": ["log>=1.0"],
    "orm": ["log", "LOG!=1.1"],
}


def test_parse_version():
    assert parse_version(" 1.10.2 ") == (1, 10, 2)
    with pytest.raises(ValueError, match="bad version"):
        parse_version("1.x")


def test_parse_pin_variants():
    assert depsolve.parse_pin("Web>=2.0, <3") == (
        "web", [(">=", (2, 0)), ("<", (3,))])
    assert depsolve.parse_pin("orm") == ("orm", [])
    assert depsolve.parse_pin("log==1.0") == ("log", [("==", (1, 0))])
    assert depsolve.parse_pin("x<=2,!=1.5,>1") == (
        "x", [("<=", (2,)), ("!=", (1, 5)), (">", (1,))])


@pytest.mark.parametrize("spec, message", [
    ("", "bad requirement"),
    ("pkg ~=1.0", "bad constraint"),
    ("pkg>=one", "bad version"),
])
def test_parse_pin_errors(spec, message):
    with pytest.raises(ValueError, match=message):
        depsolve.parse_pin(spec)


def test_satisfies():
    cons = [(">=", (1, 2)), ("<", (2,)), ("!=", (1, 5))]
    assert depsolve.satisfies("1.2", cons)
    assert depsolve.satisfies((1, 9, 9), cons)
    assert not depsolve.satisfies("1.5", cons)
    assert not depsolve.satisfies("2.0", cons)
    assert depsolve.satisfies("0.1", [])


def test_best_match_numeric_ordering():
    assert best_match(["1.2", "1.10", "1.9"], []) == "1.10"
    assert best_match(["1.2", "1.10"], [("<", (1, 5))]) == "1.2"
    assert best_match(["1.0"], [(">", (1, 0))]) is None
    assert best_match([], []) is None


def test_best_match_exclude_and_default_not_shared():
    assert best_match(["1.0", "2.0"], [], exclude=["2.0"]) == "1.0"
    assert best_match(["1.0", "2.0"], []) == "2.0"


def test_pin_to_string():
    assert pin_to_string("web", [(">=", (2, 0)), ("<", (3,))]) == "web>=2.0,<3"
    assert pin_to_string("orm", []) == "orm"


def test_build_graph_lowercases_owner():
    assert build_graph(REQS) == {
        "app": ["web", "orm", "log"], "web": ["log"], "orm": ["log", "log"]}


def test_topological_order_levels_alphabetical():
    graph = {"app": ["web", "orm"], "web": ["log"], "orm": ["log"], "cli": []}
    assert depsolve.topological_order(graph) == ["cli", "log", "orm", "web", "app"]


def test_topological_order_does_not_mutate():
    graph = {"a": ["b"], "b": []}
    depsolve.topological_order(graph)
    assert graph == {"a": ["b"], "b": []}


def test_cycle_detected():
    with pytest.raises(CycleError, match="cycle among: a, b"):
        depsolve.topological_order({"a": ["b"], "b": ["a"], "c": []})


def test_resolve_picks_highest_compatible():
    assert depsolve.resolve(REQS, INDEX) == [
        ("log", "1.0"), ("orm", "2.0"), ("web", "2.4.1"), ("app", "1.0.0")]


def test_resolve_unsatisfiable():
    reqs = {"app": ["log>=5"]}
    with pytest.raises(LookupError, match="no version of log"):
        depsolve.resolve(reqs, INDEX)


def test_resolve_missing_from_index():
    with pytest.raises(LookupError, match="no version of ghost"):
        depsolve.resolve({"app": ["ghost"]}, INDEX)
