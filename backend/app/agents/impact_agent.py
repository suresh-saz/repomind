"""If this symbol changes, what should be checked? Deterministic: no language model."""


def analyse(symbol: str, graph) -> dict:
    return graph.impact(symbol)


def tests_for_file(path: str, graph) -> list:
    return sorted({t for sid, s in graph.symbols.items() if s.path == path
                   for t in graph.impact(sid)["test_files"]})
