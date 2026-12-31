"""AI provider settings, connection test, diff review and report export."""
import time

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from ...core import config
from ...ingestion.analyzer import RepoIndex
from ...models import User
from ...repositories import repos, users
from ...services import ai_settings, llm, report, review as reviewer
from ..dependencies import current_user, index_of, owned

router = APIRouter(tags=["ai"])


class AISettings(BaseModel):
    preset: str = ""
    provider: str = Field("openai", pattern="^(openai|anthropic)$")
    base_url: str = Field("", max_length=300, pattern=r"^(https?://.*)?$")
    model: str = Field("", max_length=100)
    api_key: str = Field("", max_length=300)
    keep_key: bool = True


class Diff(BaseModel):
    diff: str = Field(min_length=10, max_length=300_000)


def admin(user: User = Depends(current_user)) -> User:
    """Settings are shared by everyone on this server, so only the first account may change them."""
    if user.id != users.first_id():
        raise HTTPException(403, "Only the first account on this server can change AI settings.")
    return user


@router.get("/ai/settings")
def get_settings(user: User = Depends(current_user)):
    return {**ai_settings.current(), "presets": ai_settings.PRESETS, "can_edit": user.id == users.first_id(), "ai": llm.available()}


@router.post("/ai/settings")
def save_settings(body: AISettings, user: User = Depends(admin)):
    key = config.LLM_API_KEY if body.keep_key and not body.api_key else body.api_key
    ai_settings.save({"provider": body.provider, "base_url": body.base_url, "model": body.model, "api_key": key})
    return {**ai_settings.current(body.preset), "ai": llm.available()}


@router.post("/ai/test")
def test(user: User = Depends(admin)):
    if not llm.available():
        raise HTTPException(400, "Choose a provider and model first, then save.")
    start = time.time()
    try:
        reply = llm.complete("Reply with the single word OK.", system="You are a connection test.", max_tokens=20)
    except Exception as exc:  # shown to the person who can fix it
        return {"ok": False, "error": llm.explain(exc)}
    return {"ok": True, "seconds": round(time.time() - start, 1), "reply": reply.strip()[:60]}


@router.get("/ai/ollama-models")
def ollama_models(user: User = Depends(admin)):
    root = (config.LLM_BASE_URL or "http://localhost:11434/v1").rstrip("/").removesuffix("/v1")
    try:
        r = httpx.get(f"{root}/api/tags", timeout=4)
        r.raise_for_status()
        return {"running": True, "models": [m["name"] for m in r.json().get("models", [])]}
    except (httpx.HTTPError, ValueError):
        return {"running": False, "models": []}


class ModelQuery(BaseModel):
    provider: str = Field("openai", pattern="^(openai|anthropic)$")
    base_url: str = Field("", max_length=300, pattern=r"^(https?://.*)?$")
    api_key: str = Field("", max_length=300)


@router.post("/ai/models")
def list_models(body: ModelQuery, user: User = Depends(admin)):
    """Ask the provider which models this key can use, so nobody has to guess a model name."""
    key = body.api_key or config.LLM_API_KEY
    if body.provider == "anthropic":
        url, headers = (body.base_url or llm.ANTHROPIC_URL).rstrip("/") + "/v1/models", {"x-api-key": key, "anthropic-version": "2023-06-01"}
    else:
        url, headers = body.base_url.rstrip("/") + "/models", ({"Authorization": f"Bearer {key}"} if key else {})
    try:
        r = httpx.get(url, headers=headers, timeout=10)
        r.raise_for_status()
        data = r.json()
        items = data.get("data") or data.get("models") or []
        names = sorted({(m.get("id") or m.get("name", "")).removeprefix("models/") for m in items if isinstance(m, dict)} - {""})
        return {"ok": True, "models": names[:200]}
    except Exception as exc:
        return {"ok": False, "models": [], "error": llm.explain(exc)}


@router.post("/repos/{repo_id}/review")
def review_diff(body: Diff, index: RepoIndex = Depends(index_of)):
    try:
        result = reviewer.review(body.diff, index.graph, index.history)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    result["summary"], result["mode"] = "", "facts"
    if llm.available() and result["findings"]:
        try:
            result["summary"] = llm.complete("Write a short code-review note for this change: what could break and what to test first. "
                                             f"Use only this evidence.\n\n{reviewer.evidence(result)}", max_tokens=600)
            result["mode"] = "llm"
        except Exception as exc:
            result["warning"] = f"AI summary failed, {llm.explain(exc)}"
    return result


@router.get("/repos/{repo_id}/report.md")
def export_report(ai: bool = False, index: RepoIndex = Depends(index_of), repo=Depends(owned)):
    summary = ""
    if ai and llm.available():
        try:
            summary = llm.complete("Write a short architecture overview of this repository for a new developer. "
                                   f"Use only this evidence.\n\n{report.facts_for_model(repo.name, index)}", max_tokens=700)
        except Exception as exc:
            summary = f"(AI summary failed: {llm.explain(exc)})"
    name = "".join(c if c.isalnum() or c in "-_" else "-" for c in repo.name.rsplit(".", 1)[0]) or "repository"
    return Response(report.build(repo.name, index, summary), media_type="text/markdown",
                    headers={"Content-Disposition": f'attachment; filename="{name}-report.md"'})
