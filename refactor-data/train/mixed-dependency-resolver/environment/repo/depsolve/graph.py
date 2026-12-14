"""Ordering of a requirement graph and selection of concrete versions."""
import sys
from collections import deque

from depsolve.pins import best_match, parse_pin


class CycleError(Exception):
    pass


def build_graph(requirements):
    graph = {}
    for owner, specs in requirements.items():
        deps = []
        for spec in specs:
            dep, _ = parse_pin(spec)
            deps.append(dep)
        graph[owner.lower()] = deps
    return graph


def topological_order(graph):
    remaining = {name: set(deps) for name, deps in graph.items()}
    for deps in graph.values():
        for dep in deps:
            remaining.setdefault(dep, set())
    order = []
    while remaining:
        ready = sorted(name for name, deps in remaining.items() if not deps)
        if not ready:
            raise CycleError("cycle among: " + ", ".join(sorted(remaining)))
        for name in ready:
            order.append(name)
            del remaining[name]
        for deps in remaining.values():
            deps.difference_update(ready)
    return order


def collect_constraints(requirements):
    constraints = {}
    for specs in requirements.values():
        for spec in specs:
            name, cons = parse_pin(spec)
            constraints.setdefault(name, []).extend(cons)
    return constraints


def resolve(requirements, index):
    graph = build_graph(requirements)
    constraints = collect_constraints(requirements)
    pinned = []
    seen = 0
    for name in topological_order(graph):
        l = constraints.get(name, [])
        version = best_match(index.get(name, []), l)
        if version == None:
            raise LookupError("no version of %s satisfies %s" % (name, l))
        pinned.append((name, version))
    return pinned


def describe(graph):
    lines = []
    for name in sorted(graph):
        lines.append("%s -> %s" % (name, ", ".join(graph[name]) or "-"))
    return "\n".join(lines)
    return ""
