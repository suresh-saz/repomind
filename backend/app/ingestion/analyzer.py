"""The pipeline from files to a ready repository. `report` receives each stage name."""
from collections import Counter
from pathlib import Path

from ..code_analysis.dependency_graph import DependencyGraph
from ..code_analysis.parser import parse_repo
from ..repositories import index_store
from ..retrieval import embeddings
from ..retrieval.retriever import SearchIndex

STAGES = ["fetch", "filter", "parse", "graph", "embed", "store"]


class RepoIndex:
    def __init__(self, repo_id, root: Path, report=lambda stage: None):
        self.root = root
        self.history = {"available": False}
        report("parse")
        modules, symbols, self.errors = parse_repo(root)
        report("graph")
        self.graph = DependencyGraph(modules, symbols)
        report("embed")
        self.search = SearchIndex(repo_id, symbols)

    def save(self, repo_id):
        index_store.save(repo_id, self.graph.symbols.values(), self.graph.relations(), self.search.chunks)

    def stats(self):
        g = self.graph
        kinds = Counter(t for t, *_ in g.relations())
        s = g.symbols.values()
        return {"files": len(g.modules), "symbols": len(g.symbols), "chunks": len(self.search.chunks),
                "functions": sum(x.kind != "class" for x in s), "classes": sum(x.kind == "class" for x in s),
                "models": sum(x.is_model for x in s), "routes": sum(1 for x in s if x.route),
                "relations": {k: kinds.get(k, 0) for k in ("calls", "imports", "references", "inherits")},
                "embeddings": embeddings.status["mode"], "parse_errors": self.errors, "history": self.history.get("available", False),
                "languages": dict(Counter(m.lang for m in g.modules.values()))}
