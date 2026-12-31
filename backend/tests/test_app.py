import io
import os
import tempfile
import zipfile
from pathlib import Path

os.environ["REPOMIND_DATA"] = tempfile.mkdtemp()
os.environ["REPOMIND_NO_DOTENV"] = "1"
os.environ["EMBEDDINGS"] = "hash"
os.environ["REPOMIND_ALLOW_UNSAFE_LOCAL_RUNNER"] = "1"  # our own demo code only

import pytest
from fastapi.testclient import TestClient

from app.ingestion import clone as ingest
from app.main import app

client = TestClient(app)
DEMO = Path(__file__).parents[2] / "sample-repositories" / "shop.zip"


def login(email):
    r = client.post("/auth/register", json={"email": email, "password": "password123"})
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture(scope="module")
def repo():
    headers = login("owner@example.com")
    r = client.post("/repos", headers=headers, files={"file": ("demo.zip", DEMO.read_bytes())})
    assert r.status_code == 202
    assert client.get("/repos", headers=headers).json()[0]["status"] == "ready"
    return f"/repos/{r.json()['id']}", headers


def test_trace_crosses_files(repo):
    base, h = repo
    steps = client.get(f"{base}/trace", params={"symbol": "shop.api.create_order"}, headers=h).json()["steps"]
    assert [s["id"] for s in steps] == ["shop.services.OrderService.total",
                                        "shop.repository.ProductRepository.find_price"]
    assert all(s["confidence"] == "resolved" for s in steps)


def test_impact_finds_route_and_tests(repo):
    base, h = repo
    r = client.get(f"{base}/impact", headers=h,
                   params={"symbol": "shop.repository.ProductRepository.find_price"}).json()
    assert r["routes"] == ["POST /orders"]
    assert r["test_files"] == ["tests/test_orders.py"]
    assert len(r["tests"]) == 2


def test_debug_separates_facts_from_causes(repo):
    base, h = repo
    trace = '''Traceback (most recent call last):
  File "/srv/x/shop/services.py", line 10, in total
    return price * quantity
TypeError: unsupported operand type(s) for *: 'NoneType' and 'int'
'''
    r = client.post(f"{base}/debug", headers=h, json={"trace": trace}).json()
    assert any("can return None" in f for f in r["verified_facts"])
    assert r["possible_causes"][0].startswith("Likely:")


def test_ask_returns_evidence(repo):
    base, h = repo
    r = client.post(f"{base}/ask", headers=h, json={"question": "how is the order total calculated?"}).json()
    assert r["mode"] == "evidence-only"
    assert "shop.services.OrderService.total" in [e["id"] for e in r["evidence"]]


def test_repair_needs_approval_and_really_runs_tests(repo):
    base, h = repo
    change = {"path": "shop/services.py", "old": "        return price * quantity",
              "new": "        if price is None:\n            raise LookupError(name)\n        return price * quantity"}
    p = client.post(f"{base}/proposals", headers=h, json=change).json()
    assert p["status"] == "pending" and "+        if price is None:" in p["diff"]
    result = client.post(f"{base}/proposals/{p['id']}/approve", headers=h).json()
    assert result["status"] == "passed", result["output"]
    assert client.post(f"{base}/proposals/{p['id']}/approve", headers=h).status_code == 409
    # the stored repository is untouched
    src = client.get(f"{base}/search", params={"q": "order total"}, headers=h).json()
    assert all("price is None" not in s["source"] for s in src)


def test_bad_fix_is_reported_as_failed(repo):
    base, h = repo
    p = client.post(f"{base}/proposals", headers=h, json={
        "path": "shop/services.py", "old": "price * quantity", "new": "price + quantity"}).json()
    assert client.post(f"{base}/proposals/{p['id']}/approve", headers=h).json()["status"] == "failed"


def test_other_users_cannot_see_repo(repo):
    base, _ = repo
    assert client.get(f"{base}/symbols", headers=login("other@example.com")).status_code == 404


def test_zip_path_traversal_rejected(tmp_path):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("../evil.py", "x=1")
    (tmp_path / "a.zip").write_bytes(buf.getvalue())
    with pytest.raises(ValueError):
        ingest.extract(tmp_path / "a.zip", tmp_path / "out")


def test_fake_citations_are_flagged(repo, monkeypatch):
    from app.services import llm
    base, h = repo
    monkeypatch.setattr(llm, "available", lambda: True)
    monkeypatch.setattr(llm, "complete", lambda prompt: "It multiplies price by quantity [E99].")
    r = client.post(f"{base}/ask", headers=h, json={"question": "order total"}).json()
    assert r["mode"] == "llm" and "E99" in " ".join(r["warnings"])


def test_github_url_validation():
    assert ingest.parse_github_url("https://github.com/pallets/click.git") == ("pallets", "click")
    for bad in ["http://github.com/a/b", "https://evil.com/a/b", "https://github.com/a/..",
                "https://github.com@evil.com/a/b", "file:///etc/passwd"]:
        with pytest.raises(ValueError):
            ingest.parse_github_url(bad)


def test_excluded_files_and_secrets_are_not_stored(tmp_path):
    with zipfile.ZipFile(tmp_path / "a.zip", "w") as zf:
        for name in ["app.py", ".env", "node_modules/x.js", "logo.png"]:
            zf.writestr(name, "x = 1")
    assert ingest.extract(tmp_path / "a.zip", tmp_path / "out") == 3
    assert [p.name for p in (tmp_path / "out").iterdir()] == ["app.py"]


def test_models_inheritance_references_and_imports(tmp_path):
    from app.ingestion.analyzer import RepoIndex
    (tmp_path / "m.py").write_text("from pydantic import BaseModel\n\nclass Item(BaseModel):\n    n: int\n\nclass Special(Item):\n    pass\n")
    (tmp_path / "s.py").write_text("from m import Item\n\ndef show(item: Item):\n    return item\n")
    index = RepoIndex("rel", tmp_path)
    kinds = {t for t, *_ in index.graph.relations()}
    assert {"inherits", "references", "imports"} <= kinds
    assert index.graph.symbols["m.Item"].is_model
    assert {a["id"] for a in index.graph.impact("m.Item")["affected"]} == {"m.Special", "s.show"}


def test_relations_are_persisted(repo):
    from app.models import RelationRow, Session
    repo_id = int(repo[0].split("/")[-1])
    with Session() as db:
        assert db.query(RelationRow).filter_by(repo_id=repo_id, type="calls").count() >= 3


def test_a_file_named_like_a_test_is_not_automatically_one(tmp_path):
    from app.ingestion.analyzer import RepoIndex
    (tmp_path / "test_runner.py").write_text("def run_tests():\n    pass\n")
    assert not RepoIndex("named", tmp_path).graph.is_test("test_runner.py")


def test_github_import_with_a_simulated_github(tmp_path, monkeypatch):
    import httpx
    real = httpx.Client(transport=httpx.MockTransport(
        lambda request: httpx.Response(200, content=DEMO.read_bytes()) if "/owner/shop/" in str(request.url)
        else httpx.Response(403)))
    monkeypatch.setattr(ingest.httpx, "stream", lambda method, url, timeout: real.stream(method, url))
    ingest.download_github("https://github.com/owner/shop", tmp_path / "a.zip")
    assert (tmp_path / "a.zip").read_bytes() == DEMO.read_bytes()
    with pytest.raises(ValueError, match="upload it instead"):
        ingest.download_github("https://github.com/owner/blocked", tmp_path / "b.zip")


def test_agent_is_multi_step_and_verifies_its_answer(repo, monkeypatch):
    from app.services import llm
    base, h = repo
    plain = client.post(f"{base}/ask", headers=h, json={"question": "order total"}).json()
    assert [s["tool"] for s in plain["steps"]][:2] == ["search", "callees"] and len(plain["steps"]) > 2

    script = iter(['{"tool": "route", "arg": "orders"}', '{"tool": "callees", "arg": "shop.api.create_order"}',
                   '{"tool": "finish", "arg": ""}'])
    def fake(prompt, system=llm.SYSTEM):
        if system is not llm.SYSTEM:
            return next(script)
        return "create_order calls `total` [E1], uses `imaginary_helper` [E9], see shop/api.py:999"
    monkeypatch.setattr(llm, "available", lambda: True)
    monkeypatch.setattr(llm, "complete", fake)
    r = client.post(f"{base}/ask", headers=h, json={"question": "what happens on POST /orders"}).json()
    assert [s["tool"] for s in r["steps"]] == ["route", "callees"]
    warnings = " ".join(r["warnings"])
    assert "E9" in warnings and "imaginary_helper" in warnings and "shop/api.py:999" in warnings


def test_java_spring_project_end_to_end(tmp_path):
    from app.ingestion.analyzer import RepoIndex
    root = tmp_path / "src/main/java/com/shop"
    (root / "web").mkdir(parents=True); (root / "service").mkdir(); (root / "model").mkdir()
    (root / "model/Order.java").write_text("package com.shop.model;\n@Entity\npublic class Order { Long id; }\n")
    (root / "service/OrderService.java").write_text("package com.shop.service;\nimport com.shop.model.Order;\npublic interface OrderService { Order find(Long id); }\n")
    (root / "service/OrderServiceImpl.java").write_text("package com.shop.service;\nimport com.shop.model.Order;\n@Service\npublic class OrderServiceImpl implements OrderService {\n  public Order find(Long id) { return null; }\n}\n")
    (root / "web/OrderController.java").write_text("package com.shop.web;\nimport com.shop.service.OrderService;\nimport com.shop.model.Order;\n@RestController\n@RequestMapping(\"/api/orders\")\npublic class OrderController {\n  @Autowired private OrderService service;\n  @GetMapping(\"/{id}\")\n  public Order get(@PathVariable Long id) { return service.find(id); }\n}\n")
    test_dir = tmp_path / "src/test/java/com/shop"; test_dir.mkdir(parents=True)
    (test_dir / "OrderControllerTest.java").write_text("package com.shop;\nimport com.shop.web.OrderController;\npublic class OrderControllerTest {\n  @Test void gets() { new OrderController().get(1L); }\n}\n")
    g = RepoIndex("java", tmp_path).graph
    assert g.symbols["com.shop.web.OrderController.get"].route == "GET /api/orders/{id}"
    assert g.symbols["com.shop.model.Order"].is_model
    steps = {s["id"]: s["confidence"] for s in g.walk("com.shop.web.OrderController.get")}
    assert steps["com.shop.service.OrderService.find"] == "resolved"
    assert steps["com.shop.service.OrderServiceImpl.find"] == "inferred"   # which implementation runs is a guess
    impact = g.impact("com.shop.service.OrderServiceImpl.find")
    assert impact["routes"] == ["GET /api/orders/{id}"] and impact["test_files"] == ["src/test/java/com/shop/OrderControllerTest.java"]


def test_javascript_mern_project_end_to_end(tmp_path):
    from app.ingestion.analyzer import RepoIndex
    files = {
        "server/app.js": 'const orders = require("./routes/orders");\napp.use("/api/orders", orders);\n',
        "server/routes/orders.js": 'const router = require("express").Router();\nconst c = require("../controllers/orders");\nrouter.get("/:id", c.get);\nmodule.exports = router;\n',
        "server/controllers/orders.js": 'const { find } = require("../services/orders");\nexports.get = async (req, res) => res.json(await find(req.params.id));\n',
        "server/services/orders.js": 'async function find(id) { return null; }\nmodule.exports = { find };\n',
        "client/src/api.ts": 'export const load = (id: string) => axios.get(`/api/orders/${id}`);\n',
        "server/tests/orders.test.js": 'const { find } = require("../services/orders");\nit("finds", async () => { await find(1); });\n',
    }
    for rel, src in files.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(src)
    g = RepoIndex("js", tmp_path).graph
    chain_ = [s["id"].split(".", 1)[1] for s in g.walk("server.routes.orders.route_GET_id")]
    assert chain_ == ["controllers.orders.get", "services.orders.find"]
    impact = g.impact("server.services.orders.find")
    assert "GET /api/orders/:id" in impact["routes"] and impact["test_files"] == ["server/tests/orders.test.js"]
    assert any(c["id"] == "client.src.api.load" for c in g.walk("server.routes.orders.route_GET_id", "up"))  # frontend calls the route


def test_java_and_node_stack_traces(tmp_path):
    from app.agents import debugging_agent
    from app.ingestion.analyzer import RepoIndex
    (tmp_path / "A.java").write_text("public class A {\n  B b = new B();\n  public int run() {\n    String s = b.find();\n    return s.length();\n  }\n}\n")
    (tmp_path / "B.java").write_text("public class B {\n  public String find() {\n    return null;\n  }\n}\n")
    g = RepoIndex("trace", tmp_path).graph
    r = debugging_agent.analyse('Exception in thread "main" java.lang.NullPointerException: x\n\tat A.run(A.java:5)\n', g)
    assert r["frames"][0]["symbol"] == "A.run" and r["possible_causes"][0].startswith("Likely: the null returned by B.find")


def _git_zip(tmp_path, hostile_config=False):
    import os, subprocess
    proj = tmp_path / "proj"
    proj.mkdir()
    env = {**os.environ, "GIT_AUTHOR_NAME": "A", "GIT_AUTHOR_EMAIL": "a@x", "GIT_COMMITTER_NAME": "A", "GIT_COMMITTER_EMAIL": "a@x"}
    git = lambda *a: subprocess.run(["git", *a], cwd=proj, check=True, capture_output=True, env=env)
    git("init", "-q")
    for i, msg in enumerate(["add", "fix crash", "bugfix in f", "feat", "fix issue"]):
        (proj / "svc.py").write_text(f"def f():\n    return {i}\n")
        (proj / "api.py").write_text(f"from svc import f\n\n\ndef g():\n    return f()  # {i}\n")
        (proj / "docs.py").write_text(f"X = {i}\n") if i < 4 else None
        git("add", "."); git("commit", "-qm", msg)
    if hostile_config:  # a malicious repository tries to run a program through its own config
        (proj / ".git" / "config").write_text('[core]\n\tfsmonitor = touch %s\n' % (tmp_path / "PWNED"))
        (proj / ".git" / "hooks").mkdir(exist_ok=True)
    archive = tmp_path / "proj.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        for f in proj.rglob("*"):
            if f.is_file():
                zf.write(f, f"proj/{f.relative_to(proj).as_posix()}")
    return archive


def test_git_history_and_risk(tmp_path):
    import shutil
    if not shutil.which("git"):
        pytest.skip("git is not installed")
    h = login("git@example.com")
    r = client.post("/repos", headers=h, files={"file": ("proj.zip", _git_zip(tmp_path).read_bytes())})
    base = f"/repos/{r.json()['id']}"
    hist = client.get(f"{base}/history", headers=h).json()
    assert hist["available"] and hist["commits"] == 5
    top = {f["path"]: f for f in hist["hot_files"]}
    assert top["svc.py"]["commits"] == 5 and top["svc.py"]["bugfixes"] == 3
    risk = client.get(f"{base}/risk", params={"symbol": "svc.f"}, headers=h).json()
    assert risk["uses_history"] and {f["name"] for f in risk["factors"]} == {"blast", "tests", "churn", "bugs", "coupling", "ownership"}
    assert any(c["path"] == "docs.py" for c in risk["coupled_files"])   # changes with svc.py but is not connected in the code
    assert 0 <= risk["score"] <= 100


def test_uploaded_git_config_is_never_used(tmp_path):
    import shutil
    if not shutil.which("git"):
        pytest.skip("git is not installed")
    h = login("evil@example.com")
    client.post("/repos", headers=h, files={"file": ("p.zip", _git_zip(tmp_path, hostile_config=True).read_bytes())})
    assert not (tmp_path / "PWNED").exists()


def test_repository_without_history_still_gets_a_structural_risk(repo):
    base, h = repo
    assert client.get(f"{base}/history", headers=h).json()["available"] is False
    risk = client.get(f"{base}/risk", params={"symbol": "shop.repository.ProductRepository.find_price"}, headers=h).json()
    assert not risk["uses_history"] and {f["name"] for f in risk["factors"]} == {"blast", "tests"}


def test_ai_settings_are_admin_only_and_never_return_the_key(repo):
    base, h = repo
    other = login("second@example.com")
    assert client.post("/ai/settings", headers=other, json={"provider": "openai", "model": "x"}).status_code == 403
    assert client.get("/ai/settings", headers=other).json()["can_edit"] is False
    r = client.post("/ai/settings", headers=h, json={"preset": "anthropic", "provider": "anthropic", "model": "claude-sonnet-5-5",
                                                     "api_key": "sk-secret-123", "keep_key": False})
    assert r.status_code == 200 and r.json()["key_set"] is True and "sk-secret-123" not in r.text
    assert "sk-secret-123" not in client.get("/ai/settings", headers=h).text
    assert client.post("/ai/settings", headers=h, json={"provider": "openai", "base_url": "file:///etc/passwd"}).status_code == 422


def test_anthropic_and_openai_wire_formats(monkeypatch):
    from app.services import llm, ai_settings
    seen = {}

    class Reply:
        def __init__(self, data): self.data = data
        def raise_for_status(self): pass
        def json(self): return self.data

    def fake_post(url, **kw):
        seen["url"], seen["kw"] = url, kw
        return Reply({"content": [{"type": "text", "text": "hi"}]} if "/v1/messages" in url
                     else {"choices": [{"message": {"content": "yo"}}]})
    monkeypatch.setattr(llm.httpx, "post", fake_post)
    ai_settings.apply({"provider": "anthropic", "model": "claude-sonnet-5-5", "api_key": "k"})
    assert llm.available() and llm.complete("q") == "hi"
    assert seen["url"] == "https://api.anthropic.com/v1/messages" and seen["kw"]["headers"]["x-api-key"] == "k"
    assert seen["kw"]["json"]["system"] and seen["kw"]["json"]["messages"][0]["role"] == "user"
    ai_settings.apply({"provider": "openai", "base_url": "http://localhost:11434/v1", "model": "m"})
    assert llm.complete("q") == "yo" and seen["url"].endswith("/chat/completions")
    assert "Authorization" not in seen["kw"]["headers"]  # no key, no empty Bearer header (httpx rejects it)
    ai_settings.apply({})  # leave AI off for the other tests
    assert not llm.available()


def test_diff_review_finds_symbols_routes_and_tests(repo):
    base, h = repo
    sym = client.get(f"{base}/symbols", headers=h).json()
    total = next(s for s in sym if s["id"] == "shop.services.OrderService.total")
    diff = (f"--- a/shop/services.py\n+++ b/shop/services.py\n@@ -{total['start']},1 +{total['start']},2 @@\n"
            " x\n+y\n")
    r = client.post(f"{base}/review", headers=h, json={"diff": diff}).json()
    assert [s["id"] for s in r["symbols"]] == ["shop.services.OrderService.total"]
    assert "POST /orders" in r["symbols"][0]["routes"] and r["tests_to_run"] and r["mode"] == "facts"
    bad = client.post(f"{base}/review", headers=h, json={"diff": "not a diff at all, sorry"})
    assert bad.status_code == 422
    unknown = client.post(f"{base}/review", headers=h, json={"diff": "+++ b/nope.py\n@@ -1 +1 @@\n+x\n"}).json()
    assert unknown["symbols"] == [] and "Not in the indexed repository" in unknown["findings"][0]


def test_report_is_markdown_and_owner_only(repo):
    base, h = repo
    r = client.get(f"{base}/report.md", headers=h)
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
    assert "## API routes" in r.text and "POST /orders" in r.text
    assert client.get(f"{base}/report.md", headers=login("third@example.com")).status_code == 404


def test_model_listing_works_for_openai_style_and_claude(repo, monkeypatch):
    base, h = repo
    from app.api.routes import ai as ai_routes
    calls = []

    class Reply:
        def raise_for_status(self): pass
        def json(self): return {"data": [{"id": "b-model"}, {"id": "a-model"}]}
    monkeypatch.setattr(ai_routes.httpx, "get", lambda url, **kw: calls.append((url, kw["headers"])) or Reply())
    r = client.post("/ai/models", headers=h, json={"provider": "openai", "base_url": "https://x.test/v1", "api_key": "k"}).json()
    assert r == {"ok": True, "models": ["a-model", "b-model"]} and calls[0][0] == "https://x.test/v1/models"
    client.post("/ai/models", headers=h, json={"provider": "anthropic", "api_key": "k"})
    assert calls[1][0] == "https://api.anthropic.com/v1/models" and calls[1][1]["x-api-key"] == "k"
    assert client.post("/ai/models", headers=login("fourth@example.com"), json={}).status_code == 403
