"""What the agent can do with a repository. Every tool only reads the index, never runs code."""

MAX_SOURCE = 2500


def search(index, query, limit=4):
    return index.search.search(query, limit)


def callees(graph, sid, limit=6):
    return [(c, f"called by {sid} ({conf})") for c, _, conf in graph.out.get(sid, [])[:limit]]


def callers(graph, sid, limit=5):
    return [(c, f"calls {sid} ({conf})") for c, _, conf in graph.inc.get(sid, [])[:limit]]


def users(graph, sid, limit=5):
    """Code that references or inherits from this symbol (models, types, base classes)."""
    return [(u, f"{kind} {sid}") for u, _, kind in graph.uses.get(sid, [])[:limit]]


def find_route(graph, fragment, limit=4):
    fragment = fragment.lower()
    return [(s.id, f"route {s.route}") for s in graph.symbols.values() if s.route and fragment in s.route.lower()][:limit]


def neighbours(graph, seeds, limit=10):
    """Search hits plus what they call and who calls them: {symbol id: why}."""
    chosen = {sid: "search match" for sid in seeds}
    for sid in seeds:
        for other, why in callees(graph, sid, 4) + callers(graph, sid, 2):
            chosen.setdefault(other, why)
    return dict(list(chosen.items())[:limit])
