"""AI provider settings that can be changed from the app. Saved in the data folder, the key is never sent back."""
import json
import os

from ..core import config

PRESETS = {
    "gemini": {"label": "Google Gemini", "provider": "openai", "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
               "model": "gemini-3.8-flash", "needs_key": True, "help": "Get a free key at aistudio.google.com/apikey, paste it below, then Save and Test connection."},
    "ollama": {"label": "Ollama (local, free)", "provider": "openai", "base_url": "http://localhost:11434/v1",
               "model": "qwen2.5-coder:7b", "needs_key": False, "help": "Install Ollama, then run: ollama pull qwen2.5-coder:7b"},
    "anthropic": {"label": "Claude (Anthropic)", "provider": "anthropic", "base_url": "", "model": "claude-sonnet-5-5",
                  "needs_key": True, "help": "Key from console.anthropic.com"},
    "openai": {"label": "OpenAI", "provider": "openai", "base_url": "https://api.openai.com/v1", "model": "gpt-5-mini",
               "needs_key": True, "help": "Key from platform.openai.com"},
    "groq": {"label": "Groq", "provider": "openai", "base_url": "https://api.groq.com/openai/v1", "model": "openai/gpt-oss-20b",
             "needs_key": True, "help": "Free key from console.groq.com"},
    "openrouter": {"label": "OpenRouter (hundreds of models)", "provider": "openai", "base_url": "https://openrouter.ai/api/v1",
                   "model": "anthropic/claude-sonnet-5-5", "needs_key": True, "help": "One key for many models, from openrouter.ai/keys"},
    "mistral": {"label": "Mistral", "provider": "openai", "base_url": "https://api.mistral.ai/v1", "model": "mistral-large-latest",
                "needs_key": True, "help": "Key from console.mistral.ai"},
    "deepseek": {"label": "DeepSeek", "provider": "openai", "base_url": "https://api.deepseek.com/v1", "model": "deepseek-chat",
                 "needs_key": True, "help": "Key from platform.deepseek.com"},
    "together": {"label": "Together AI", "provider": "openai", "base_url": "https://api.together.xyz/v1", "model": "",
                 "needs_key": True, "help": "Key from api.together.ai; use List models to pick one"},
    "xai": {"label": "xAI", "provider": "openai", "base_url": "https://api.x.ai/v1", "model": "", "needs_key": True,
            "help": "Key from console.x.ai; use List models to pick one"},
    "lmstudio": {"label": "LM Studio (local)", "provider": "openai", "base_url": "http://localhost:1234/v1", "model": "",
                 "needs_key": False, "help": "Start the local server in LM Studio, then use List models"},
    "custom": {"label": "Other OpenAI-compatible", "provider": "openai", "base_url": "", "model": "", "needs_key": False, "help": ""},
}
FILE = lambda: config.DATA_DIR / "ai_settings.json"  # noqa: E731


def apply(values: dict):
    config.LLM_PROVIDER = values.get("provider", "openai")
    config.LLM_BASE_URL = values.get("base_url", "")
    config.LLM_MODEL = values.get("model", "")
    config.LLM_API_KEY = values.get("api_key", "")
    if not os.getenv("EMBED_BASE_URL"):
        config.EMBED_BASE_URL = config.LLM_BASE_URL
    if not os.getenv("EMBED_API_KEY"):
        config.EMBED_API_KEY = config.LLM_API_KEY


def load():
    """Saved settings win over .env, so the screen always shows what is really in use."""
    try:
        apply(json.loads(FILE().read_text()))
    except (OSError, ValueError):
        pass


def save(values: dict):
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    path = FILE()
    path.write_text(json.dumps(values))
    try:
        path.chmod(0o600)
    except OSError:
        pass
    apply(values)


def current(preset: str = "") -> dict:
    return {"provider": config.LLM_PROVIDER, "base_url": config.LLM_BASE_URL, "model": config.LLM_MODEL,
            "key_set": bool(config.LLM_API_KEY), "preset": preset}
