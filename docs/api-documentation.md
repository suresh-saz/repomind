# API

Interactive version while the backend runs: http://127.0.0.1:8000/docs

All endpoints except `/auth/*` need the header `Authorization: Bearer <token>`.

| Method | Path | Parameters |
|---|---|---|
| POST | `/auth/register` | email, password |
| POST | `/auth/login` | email, password |
| GET | `/repos` | - |
| POST | `/repos` | file |
| POST | `/repos/github` | url |
| GET | `/repos/{repo_id}/symbols` | - |
| GET | `/repos/{repo_id}/source` | symbol |
| GET | `/repos/{repo_id}/trace` | symbol |
| GET | `/repos/{repo_id}/search` | q |
| POST | `/repos/{repo_id}/ask` | question |
| GET | `/config` | - |
| POST | `/repos/{repo_id}/debug` | trace |
| POST | `/repos/{repo_id}/suggest` | symbol, problem |
| POST | `/repos/{repo_id}/proposals` | path, old, new |
| POST | `/repos/{repo_id}/proposals/{pid}/approve` | pid |
| GET | `/repos/{repo_id}/impact` | symbol |

## Added in v3
- `GET /repos/{id}/risk?symbol=<id>` returns `score` (0-100), `level`, and a `factors` list (name, weight, value, reason). Also `coupled`: files that change together but have no code link.
- `GET /repos/{id}/history` returns `available`, `shallow`, `hot_files`, `commits` and `authors`. When no git data exists, `available` is false.
- `POST /repos/{id}/ask` now also returns `steps`, the tools the agent called and how many new facts each added.
- `GET /repos/{id}` stats include `languages` and `history`.

## AI settings, review, report
- `GET /ai/settings`, `POST /ai/settings` (first account only), `POST /ai/test`, `GET /ai/ollama-models`.
- `POST /repos/{id}/review` with `{diff}` returns `symbols`, `findings`, `tests_to_run`, `level`, `summary`.
- `GET /repos/{id}/report.md?ai=true|false` downloads a Markdown report.
