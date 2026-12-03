from types import SimpleNamespace

import pytest

from app import config
from app.agent import llm


def test_ask_llm_uses_groq_configuration(monkeypatch):
    captured = {}

    class FakeOpenAI:
        def __init__(self, **kwargs):
            captured["client"] = kwargs
            self.chat = SimpleNamespace(
                completions=SimpleNamespace(create=self.create_completion)
            )

        def create_completion(self, **kwargs):
            captured["request"] = kwargs
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content="answer"))]
            )

    monkeypatch.setattr(config, "GROQ_API_KEY", "test-key")
    monkeypatch.setattr(config, "GROQ_MODEL", "test-model")
    monkeypatch.setattr(llm, "OpenAI", FakeOpenAI)

    assert llm.ask_llm([{"role": "user", "content": "hello"}], json_mode=True) == "answer"
    assert captured["client"] == {
        "api_key": "test-key",
        "base_url": "https://api.groq.com/openai/v1",
        "timeout": 30,
    }
    assert captured["request"]["model"] == "test-model"
    assert captured["request"]["response_format"] == {"type": "json_object"}


def test_ask_llm_requires_groq_api_key(monkeypatch):
    monkeypatch.setattr(config, "GROQ_API_KEY", "")

    with pytest.raises(llm.LLMNotConfiguredError, match="GROQ_API_KEY"):
        llm.ask_llm([])
