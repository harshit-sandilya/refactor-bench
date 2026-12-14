"""Ordering of a requirement graph and selection of concrete versions."""

from depsolve.pins import best_match, parse_pin


class CycleError(Exception):
    """Raised when the requirement graph contains a dependency cycle."""


def build_graph(requirements: dict[str, list[str]]) -> dict[str, list[str]]:
    """Map each (lower-cased) owner to the names it depends on."""
    return {
        owner.lower(): [parse_pin(spec)[0] for spec in specs]
        for owner, specs in requirements.items()
    }


def topological_order(graph: dict[str, list[str]]) -> list[str]:
    """Order names so dependencies come first, alphabetical per level.

    Raises:
        CycleError: if some names depend on each other in a cycle.
    """
    remaining = {name: set(deps) for name, deps in graph.items()}
    for deps in graph.values():
        for dep in deps:
            remaining.setdefault(dep, set())
    order: list[str] = []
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


def collect_constraints(requirements: dict[str, list[str]]) -> dict:
    """Merge the constraints placed on each package by all requirements."""
    constraints: dict[str, list] = {}
    for specs in requirements.values():
        for spec in specs:
            name, cons = parse_pin(spec)
            constraints.setdefault(name, []).extend(cons)
    return constraints


def resolve(
    requirements: dict[str, list[str]], index: dict[str, list[str]]
) -> list[tuple[str, str]]:
    """Pick the best version of every package, dependencies first.

    Raises:
        LookupError: if no available version satisfies a package.
        CycleError: if the requirements are cyclic.
    """
    graph = build_graph(requirements)
    constraints = collect_constraints(requirements)
    pinned = []
    for name in topological_order(graph):
        wanted = constraints.get(name, [])
        version = best_match(index.get(name, []), wanted)
        if version is None:
            raise LookupError(
                "no version of %s satisfies %s" % (name, wanted)
            )
        pinned.append((name, version))
    return pinned
