"""All settings come from environment variables, with safe local defaults."""
import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

# backend/.env works the same on Windows, Mac and Linux
if os.getenv("REPOMIND_NO_DOTENV") != "1":
    load_dotenv(Path(__file__).resolve().parents[2] / ".env")
    load_dotenv(Path(__file__).resolve().parents[3] / ".env")

DATA_DIR = Path(os.getenv("REPOMIND_DATA", "./data")).resolve()
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{DATA_DIR / 'repomind.db'}")
QDRANT_URL = os.getenv("QDRANT_URL", "")          # empty = in-memory Qdrant
JWT_SECRET = os.getenv("JWT_SECRET") or secrets.token_hex(32)  # random = logins reset on restart
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "openai")  # openai = any OpenAI-compatible endpoint | anthropic
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "")      # any OpenAI-compatible endpoint
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "")
# local = free semantic model on your PC (fastembed) | hash = word matching only | api = EMBED_MODEL
EMBEDDINGS = os.getenv("EMBEDDINGS", "local")
EMBED_MODEL = os.getenv("EMBED_MODEL", "")
EMBED_BASE_URL = os.getenv("EMBED_BASE_URL") or LLM_BASE_URL
EMBED_API_KEY = os.getenv("EMBED_API_KEY") or LLM_API_KEY
LOCAL_EMBED_MODEL = os.getenv("LOCAL_EMBED_MODEL", "BAAI/bge-small-en-v1.5")
SANDBOX_IMAGE = os.getenv("SANDBOX_IMAGE", "repomind-sandbox")
ALLOW_UNSAFE_LOCAL_RUNNER = os.getenv("REPOMIND_ALLOW_UNSAFE_LOCAL_RUNNER") == "1"

MAX_ZIP_BYTES = int(os.getenv("REPOMIND_MAX_UPLOAD_MB", "50")) * 1024 * 1024      # uploaded ZIP
MAX_DOWNLOAD_BYTES = int(os.getenv("REPOMIND_MAX_DOWNLOAD_MB", "300")) * 1024 * 1024  # GitHub snapshot, streamed to disk
MAX_FILE_BYTES = 1024 * 1024  # one source file; bigger ones are data, not code
MAX_UNZIPPED_BYTES = 100 * 1024 * 1024
MAX_FILES = 3000
