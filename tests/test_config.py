import pytest
from shobhit.config import load_settings

def test_free_router_allowed(monkeypatch):
    monkeypatch.setattr("shobhit.config.load_dotenv", lambda: None)
    monkeypatch.setenv("OPENROUTER_API_KEY", "test")
    monkeypatch.setenv("OPENROUTER_MODEL", "openrouter/free")
    assert load_settings().model == "openrouter/free"

def test_paid_model_rejected(monkeypatch):
    monkeypatch.setattr("shobhit.config.load_dotenv", lambda: None)
    monkeypatch.setenv("OPENROUTER_API_KEY", "test")
    monkeypatch.setenv("OPENROUTER_MODEL", "vendor/paid")
    with pytest.raises(RuntimeError, match="Free models only"):
        load_settings()
