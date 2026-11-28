"""Dependency graph queries over an element table (an element depends on what it needs to run)."""

from __future__ import annotations

from collections import deque

from telco.noc.records import Element


def dependents(elements: dict[str, Element], element_id: str) -> list[str]:
    """Every element that transitively depends on `element_id`, sorted."""
    inverse: dict[str, list[str]] = {}
    for e in elements.values():
        for dep in e.depends_on:
            inverse.setdefault(dep, []).append(e.id)
    seen: set[str] = set()
    queue = deque([element_id])
    while queue:
        for child in inverse.get(queue.popleft(), ()):
            if child not in seen:
                seen.add(child)
                queue.append(child)
    return sorted(seen)


def dependent_sites(elements: dict[str, Element], element_id: str) -> list[str]:
    return [i for i in dependents(elements, element_id) if elements[i].kind == "site"]


def _forward(elements: dict[str, Element], src: str, dst: str) -> list[str] | None:
    previous: dict[str, str | None] = {src: None}
    queue = deque([src])
    while queue:
        node = queue.popleft()
        if node == dst:
            break
        for dep in elements[node].depends_on:
            if dep not in previous:
                previous[dep] = node
                queue.append(dep)
    if dst not in previous:
        return None
    out, cur = [], dst
    while cur is not None:
        out.append(cur)
        cur = previous[cur]
    return out[::-1]


def path(elements: dict[str, Element], src: str, dst: str) -> list[str] | None:
    """Dependency chain from the dependent to what it needs, in either direction of query."""
    found = _forward(elements, src, dst)
    if found is None:
        back = _forward(elements, dst, src)
        return back[::-1] if back else None
    return found
