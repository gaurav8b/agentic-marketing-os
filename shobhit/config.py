"""Local configuration."""
import os
from dataclasses import dataclass
from dotenv import load_dotenv

@dataclass(frozen=True)
class Settings:
    api_key: str
    model: str
    max_tokens: int

def load_settings():
    load_dotenv()
    key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not key:
        raise RuntimeError("OPENROUTER_API_KEY missing from project-root .env")
    model = os.getenv("OPENROUTER_MODEL", "openrouter/free").strip()
    if model != "openrouter/free" and not model.endswith(":free"):
        raise RuntimeError("Free models only: use openrouter/free or a model ID ending :free")
    try:
        tokens = int(os.getenv("OPENROUTER_MAX_TOKENS", "900"))
    except ValueError:
        raise RuntimeError("OPENROUTER_MAX_TOKENS must be an integer")
    if not 1 <= tokens <= 4000:
        raise RuntimeError("OPENROUTER_MAX_TOKENS must be 1–4000")
    return Settings(key, model, tokens)
