# RepoMind
**Understand. Debug. Trace. Verify.**

RepoMind turns a Python, Java, JavaScript or TypeScript repository into a searchable call graph and answers questions with evidence from the actual source. It is not the first tool of its kind. Its value is one workflow that stays honest about what it knows.

## 1. Run it

You need Python 3.11+ and Node 20+. Docker is only needed for isolated test runs.

**Backend**, first terminal:
```bash
cd backend
python -m venv .venv
```
Activate it with the line for your terminal:

| Terminal | Command |
|---|---|
| Git Bash on Windows | `source .venv/Scripts/activate` |
| PowerShell | `.\.venv\Scripts\Activate.ps1` |
| Command Prompt | `.venv\Scripts\activate.bat` |
| Mac or Linux | `source .venv/bin/activate` |

```bash
pip install -r requirements.txt
python -m uvicorn app.main:app --port 8000
```

**Frontend**, second terminal:
```bash
cd frontend
npm install
npm run dev            # open http://localhost:5173
```

Create an account (password of 8+ characters), then paste a public GitHub link or upload `sample-repositories/shop.zip`.

The **first** indexing downloads a free embedding model, so give it a few minutes. If the download fails, search matches words only and the Overview tab says so. Restart the backend to retry.

Semantic search is optional. After the main install, run `pip install -r requirements-semantic.txt`. It needs Python 3.13 or older, because `onnxruntime` has no wheels for Python 3.14 and 3.15 yet.

## 1a. Turn on AI answers (optional)
1. Copy `.env.example` to `backend/.env`.
2. Remove the `#` from one provider block. Ollama is free and keeps your code on your PC. Groq and Gemini need a key and receive code snippets. Model names change, so check the provider's list if one is rejected.
3. Run `python check_ai.py` in `backend`, then restart the backend.

Never commit or share `.env`.

## 1b. Run tests from the Repair tab
With Docker: `docker build -t repomind-sandbox -f sandbox.Dockerfile .` in `backend`.

Without Docker, for code you trust only: add `REPOMIND_ALLOW_UNSAFE_LOCAL_RUNNER=1` to `backend/.env` and restart.

## 2. How a request flows

```
Add repo   -> GitHub or ZIP -> filter -> AST parse -> graph -> chunks -> embeddings -> store
Question   -> retrieve -> expand along graph -> answer -> verify citations  (LangGraph)
Fix        -> diff -> your approval -> patch a COPY -> tests in sandbox -> real result
```

Folder-by-folder detail is in [docs/architecture.md](docs/architecture.md), with [the API](docs/api-documentation.md) and [the tables](docs/database-schema.md).

## 3. The five features

### 3.1 Hybrid code understanding
**What the code says.** `code_analysis/parser.py` uses Python's `ast` module. It reads code without running it, and records each function, class and method with its file, line range, decorators and calls.

**How it connects.** `code_analysis/call_graph.py` turns a written call such as `self.products.find_price(...)` into a real target:
1. `self.products = ProductRepository()` was seen, so `products` has type `ProductRepository`.
2. `ProductRepository` was imported from `shop.repository`.
3. So the target is `shop.repository.ProductRepository.find_price`.

Each link is labelled `resolved` (followed through the code) or `inferred` (a guess, such as the only method in the repo with that name, or a test calling a URL that matches a route). Guesses appear as dashed lines.

**Search.** Two rankings are merged with Reciprocal Rank Fusion, `score = sum of 1 / (60 + rank)`:
- BM25 keyword scoring, after splitting `createOrder` and `create_order` into `create`, `order`.
- Vector similarity in Qdrant.

The default is a free local model (`BAAI/bge-small-en-v1.5`), which can match meaning as well as words. If it is unavailable, only keyword ranking is used.

### 3.2 Cross-file execution tracing
**Try it:** Trace tab, choose `POST /orders`.

It shows `create_order → OrderService.total → ProductRepository.find_price`, each with its call line. This is a breadth-first walk down the graph with a visited set, so recursion cannot loop forever. It shows what *can* be called, not the order or condition of one real run.

### 3.3 Evidence-based debugging
**Try it:** Debug tab, paste:
```
Traceback (most recent call last):
  File "/srv/app/shop/services.py", line 10, in total
    return price * quantity
TypeError: unsupported operand type(s) for *: 'NoneType' and 'int'
```
- **Verified facts:** the line is inside `OrderService.total`; it calls `find_price`, which can return `None`.
- **Possible causes:** the unchecked `None` is used in multiplication. This is labelled likely, not proven.

If the line does not belong to the named function, RepoMind warns that your traceback may be from another version of the code.

### 3.4 Change-impact analysis
**Try it:** Impact tab, choose `find_price`.

The same graph is walked **upwards** to callers. You get the affected route `POST /orders` and the tests in `tests/test_orders.py`. A missing test does not mean a change is safe.

### 3.5 Verified code repair
**Try it:** Repair tab, choose `OrderService.total`, replace the last line with:
```python
        if price is None:
            raise LookupError(name)
        return price * quantity
```
Click **Show diff**, then **Approve and run tests**.

Safeguards:
- The text to replace must match exactly once, and Python must still parse.
- Nothing runs before approval, and a proposal can be approved only once.
- The patch goes into a temporary copy. Your stored repository is not changed.
- The container has no network, a read-only filesystem, no Linux capabilities, a non-root user, memory/CPU/process limits and a 60-second timeout.
- With no Docker the result is `not_run`, never a fake pass.

"Passed" means only that the selected tests passed. The test-run output comes from the repository's own code, so a hostile repository could fake it.

`REPOMIND_ALLOW_UNSAFE_LOCAL_RUNNER=1` runs tests directly on your machine. Use it only for code you wrote.

The sandbox image holds only pytest, FastAPI and httpx. Add your project's dependencies to `sandbox.Dockerfile` and rebuild.

## 4. Where the AI fits
The graph, tracing, impact and traceback mapping use **no AI**, so they are repeatable.

A model is used only to write answers and suggest fixes. Set `LLM_BASE_URL`, `LLM_API_KEY` and `LLM_MODEL` to any OpenAI-compatible endpoint.

The LangGraph steps are `retrieve → expand → answer → verify`. The model sees only numbered evidence and must cite it. `verify` flags citations that do not exist. It checks that a citation exists, **not** that the claim is correct. Using a hosted model sends code snippets to that provider.

## 5. Security
- Passwords: salted PBKDF2. Sessions: 8-hour JWT.
- Every repository request checks ownership; others get 404.
- GitHub links: only `https://github.com/owner/repo`, fetched from GitHub's download host, 300 MB download limit (data and model files are skipped, so only code counts).
- `.env` files, dependency folders and binaries are never stored.
- Uploads: 50 MB limit (set `REPOMIND_MAX_UPLOAD_MB`), files over 1 MB skipped, file-count and expanded-size limits, path traversal blocked, symlinks skipped.
- Repository text is treated as untrusted in the model prompt. This reduces prompt injection but cannot fully prevent it.

Before putting it online, add HTTPS, rate limiting, per-user quotas, repository deletion, and a sandbox worker on a separate machine.

## 6. Test and measure
```bash
cd backend
python -m pytest -q      # 15 tests
python evaluate.py       # search benchmark on the installed click and httpx packages
```

Word matching only, 18 questions:

| Search | Right answer first | In top 5 | MRR |
|---|---|---|---|
| Keyword | 7 | 12 | 0.50 |
| Hashed-word vectors | 2 | 6 | 0.20 |
| Fusing the two (old design) | 3 | 8 | 0.29 |

Fusing weak vectors made results worse, so hybrid now ignores hashed vectors. **The real embedding model has not been measured yet.** Run `evaluate.py` on your PC to get keyword, vector and hybrid numbers with it. If hybrid does not beat keyword, report that too. The package versions you have may change the numbers slightly.

## 6b. What v3 adds
- **Java, JavaScript, TypeScript.** Spring routes, JPA entities, Express and Nest routes, Mongoose models, React components, and frontend `fetch`/`axios` calls linked to backend routes. Samples: `sample-repositories/java-library.zip` and `mern-orders.zip`.
- **Multi-step agent.** With a model configured, it chooses tools (search, callees, callers, users, route) for up to 6 steps, then answers; the Ask tab shows "How it investigated". Without a model it runs a fixed plan.
- **Git history and change risk.** The History tab lists hot files, bug-fix commits and files that change together. Impact shows a 0-100 risk score from blast radius 0.30, churn 0.20, bug fixes 0.20, missing tests 0.15, coupling 0.10 and ownership 0.05, each factor explained. Git runs with the uploaded config ignored, so a hostile `.git/config` cannot execute anything.
- After pulling v3, run `pip install -r requirements.txt` again for the Tree-sitter packages.

## 6c. AI provider, review and reports
- **AI settings** (sidebar): pick Gemini, Claude, OpenAI, Ollama, LM Studio, OpenRouter, Mistral, DeepSeek, Groq, Together, xAI or any OpenAI-compatible URL; List models asks the provider what your key can use, paste a key, press Test connection. Saved in `data/ai_settings.json` on your PC; the key is never sent back to the browser. Only the first account on the server can change it. `.env` still works.
- **Ollama:** install it, run `ollama pull qwen2.5-coder:7b`, choose "Ollama" in AI settings. It lists your installed models and no key is needed.
- **Review tab:** paste `git diff`; get changed functions, callers, routes, tests to run and a risk level. The AI note is written only from those facts.
- **Reports:** Overview has Download report (Markdown), with an optional AI summary labelled as AI-written.
- Tested with a fake local model server, not a real Ollama, Claude or OpenAI endpoint.

## 7. Verification status
| Checked | Not checked yet |
|---|---|
| 27 automated tests | A real embedding model or language model |
| Frontend type-check and build | A live GitHub download (blocked here; tested with a simulated reply) |
| Browser walkthrough of every tab and phone width, with the Java and MERN samples | PostgreSQL and Qdrant server modes |
| Docker isolation flags, with a stand-in image | The two Dockerfile image builds |
| | Running on Windows |

## 8. Limits and next steps
- Languages: Python (built-in `ast`), Java, JavaScript and TypeScript (Tree-sitter). Other languages are skipped.
- Java/JS calls through interfaces, injected fields and Spring Data or Mongoose methods are *inferred*, and shown as such. Reflection, dynamic `require`, and runtime-built URLs are missed.
- Git history needs a `.git` folder inside the ZIP or a public GitHub URL (shallow, so older history may be missing). Without it the risk score uses blast radius and tests only.
- Private GitHub repositories are not supported.
- Dynamic calls (`getattr`, plugins) are missed. Router prefixes added through `include_router` are not followed.
- Label more questions on more repositories, and measure call-edge precision against hand-checked edges.

**How to describe it honestly:** "Built a repository-analysis assistant using Python AST call graphs, hybrid retrieval, a LangGraph workflow and approval-gated sandboxed testing." Quote only numbers you have measured yourself.
#   r e p o m i n d  
 