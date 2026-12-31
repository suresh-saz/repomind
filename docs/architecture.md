# Architecture

## Indexing pipeline
```
GitHub URL / ZIP upload        api/routes/repositories.py
  -> validate and download     ingestion/clone.py
  -> skip excluded files       ingestion/file_filter.py
  -> parse source              code_analysis/parser.py, symbols.py, imports.py
  -> relationships and graph   code_analysis/call_graph.py, dependency_graph.py
  -> chunks                    retrieval/chunker.py
  -> embeddings                retrieval/embeddings.py, vector_store.py
  -> PostgreSQL + Qdrant       repositories/index_store.py
  -> ready
```
`ingestion/analyzer.py` runs the steps in order and `services/indexing.py` runs it as a background job.

## Layers
| Folder | Holds |
|---|---|
| `api` | HTTP routes and permission checks |
| `schemas` | Request shapes |
| `services` | Indexing job, language model calls |
| `repositories` | Database queries |
| `models` | Tables |
| `code_analysis` | Static analysis, no AI |
| `retrieval` | Keyword and vector search |
| `agents` | LangGraph workflow, debugging and impact |
| `execution` | Diffs, sandbox, test runs |
| `core` | Settings, logging, passwords and tokens |

## Choices worth explaining in an interview
- **GitHub snapshot, not `git clone`.** A ZIP of the default branch needs no git, runs no hooks and reuses the upload checks.
- **Calls are separate from other relationships.** Trace follows calls only. Impact also follows references and inheritance.
- **Certainty is stored.** Each call is `resolved` or `inferred`, and one inferred link makes the whole chain inferred.
- **The database is a record, not the cache.** The API rebuilds the in-memory graph from the stored source after a restart. Embeddings are reused when the code and model are unchanged.

## Languages and history (v3)
Every language maps to one `Symbol`/`Module` model, so the graph, search, trace, impact and debug code is shared. Python uses `ast`; Java, JS and TS use Tree-sitter (`java_parser.py`, `js_parser.py`), followed by a `finalize_*` pass that resolves imports. Calls carry a confidence: `resolved`, or `inferred` (interface to implementation, injected fields, model methods); one inferred link makes the whole chain inferred.

`services/history.py` reads git objects without executing repository code and writes `history.json`. `services/risk.py` combines it with the graph.

The agent (`agents/graph.py`) is: start, decide, act (loop, max 6), answer, verify. The verify step flags citations, names or `file:line` references that are not in the gathered evidence.
