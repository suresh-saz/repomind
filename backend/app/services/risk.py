"""How risky is changing this code?  A transparent score built from six named factors.

It is a heuristic for deciding where to look first, not a prediction. Each factor is shown with its
reason, and the weights are listed here so they can be argued with.
"""
from . import history as git

WEIGHTS = {"blast": 0.30, "churn": 0.20, "bugs": 0.20, "tests": 0.15, "coupling": 0.10, "ownership": 0.05}


def assess(sid: str, graph, history: dict) -> dict:
    impact = graph.impact(sid)
    sym = graph.symbols[sid]
    reach = len(impact["affected"]) + 2 * len(impact["routes"])
    factors = {
        "blast": (min(1, reach / 15), f"{len(impact['affected'])} other symbols and {len(impact['routes'])} routes depend on it"),
        "tests": (0.0 if impact["test_files"] else 1.0,
                  f"{len(impact['test_files'])} test files reach it" if impact["test_files"] else "no test reaches it"),
    }
    coupled, path, stats = [], "", None
    if history.get("available"):
        path, stats = git.stats_for(history, sym.path)
    if stats:
        files = history["files"]
        ranked = sorted(s["commits"] for s in files.values())
        rank = ranked.index(stats["commits"]) / max(len(ranked) - 1, 1)
        factors["churn"] = (rank, f"{stats['commits']} commits touched this file, more than {round(rank * 100)}% of files")
        ratio = stats["bugfixes"] / stats["commits"] if stats["commits"] else 0
        factors["bugs"] = (ratio * min(1, stats["commits"] / 5), f"{stats['bugfixes']} of {stats['commits']} commits mention a fix or bug")
        statically_linked = {a["path"] for a in impact["affected"]} | {sym.path}
        coupled = [{"path": p, "together": n} for p, n in stats["partners"]
                   if not any(p == s or p.endswith("/" + s) or s.endswith("/" + p) for s in statically_linked)]
        factors["coupling"] = (min(1, len(coupled) / 3), f"{len(coupled)} files usually change with it but are not connected in the code")
        sole = stats["top_author_share"] >= 0.9 and stats["commits"] >= 5
        factors["ownership"] = (1.0 if sole else 0.0, "one person wrote nearly all of it" if sole else f"{stats['authors']} authors")
    used = {k: v for k, v in factors.items()}
    total = sum(WEIGHTS[k] for k in used)
    score = round(100 * sum(WEIGHTS[k] * v[0] for k, v in used.items()) / total)
    return {"symbol": sid, "score": score, "level": "low" if score < 35 else "medium" if score < 65 else "high",
            "factors": [{"name": k, "value": round(v[0], 2), "weight": WEIGHTS[k], "detail": v[1]} for k, v in used.items()],
            "coupled_files": coupled, "uses_history": stats is not None,
            "note": ("Built from code structure only, because no git history matched this file."
                     if stats is None else "A guide for where to look first, not a prediction.")}
