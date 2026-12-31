"""REST API. Every repository route checks that the caller owns the repository."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api.routes import ai, analysis, auth, chat, debugging, impact, repositories, search
from .core.logging import setup_logging

setup_logging()
from .services import ai_settings
ai_settings.load()
app = FastAPI(title="RepoMind")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"],
                   allow_methods=["*"], allow_headers=["*"])
for module in (auth, repositories, analysis, search, chat, debugging, impact, ai):
    app.include_router(module.router)
