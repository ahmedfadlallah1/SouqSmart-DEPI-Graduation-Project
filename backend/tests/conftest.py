# pytest runs this file automatically before the tests.
# It prepares a safe test environment:
#   - a temporary database built from the frozen synthetic catalog fixture
#   - a fake Redis (a plain dictionary), so tests do not need a Redis server
#   - a fake AI, so tests do not need a Groq key and always give the same answers

import json
import re
from pathlib import Path

import pytest

from app.agent import memory
from app.database.connection import get_connection
from app.database.seed import seed_database


class WordCountEmbedding:
    """Small deterministic embeddings keep tests independent of model downloads."""

    def __call__(self, input):
        vectors = []
        for text in input:
            vector = [0.0] * 64
            for word in re.findall(r"[a-z]+", text.lower()):
                vector[sum(map(ord, word)) % 64] += 1.0
            vectors.append(vector)
        return vectors

    def name(self):
        return "word-count-test"

    def embed_query(self, input):
        return self(input)

    def is_legacy(self):
        return False


@pytest.fixture(autouse=True)
def use_fake_embeddings(monkeypatch, tmp_path):
    """Tests must not download or modify the real Chroma model/index."""
    from app.tools import semantic

    monkeypatch.setattr(semantic, "get_embedding_function", lambda: WordCountEmbedding())
    monkeypatch.setattr(semantic, "CHROMA_PATH", tmp_path / "chroma")


def set_sample_catalog_offers():
    # Only the isolated legacy fixture gets synthetic stock and price evidence.
    from contextlib import closing
    with closing(get_connection()) as connection, connection:
        connection.execute("UPDATE products SET stock_status = 'in_stock', price_status = 'verified' WHERE price_egp > 0")


@pytest.fixture
def populate_sample_offers():
    return set_sample_catalog_offers


@pytest.fixture(scope="session", autouse=True)
def use_temporary_database(tmp_path_factory):
    temporary_file = tmp_path_factory.mktemp("database") / "test.db"

    # Point the app at the temporary file only while the tests run.
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("app.database.connection.DATABASE_PATH", temporary_file)
        patch.setattr("app.database.seed.CATALOG_PATH", Path(__file__).parent / "fixtures" / "catalog_sample_v1.csv")
        seed_database()
        set_sample_catalog_offers()
        yield


@pytest.fixture(scope="session", autouse=True)
def disable_langfuse_for_tests():
    """Tests must never send real traces, even when .env has Langfuse keys."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("app.config.LANGFUSE_ENABLED", False)
        patch.setattr("app.observability.LANGFUSE_ENABLED", False)
        patch.setattr("app.observability._client", None)
        yield


class FakeRedis:
    """Works like the few Redis commands we use, but keeps everything in a dictionary."""

    def __init__(self):
        self.data = {}

    def get(self, key):
        return self.data.get(key)

    def setex(self, key, seconds, value):
        self.data[key] = value

    def ping(self):
        return True


@pytest.fixture(autouse=True)
def clean_state(monkeypatch):
    """Before every test: empty cache, no conversations, empty request log."""
    fake_redis = FakeRedis()
    monkeypatch.setattr("app.cache.get_client", lambda: fake_redis)
    memory.clear_all_sessions()

    connection = get_connection()
    connection.execute("DELETE FROM request_logs")
    connection.commit()
    connection.close()
    return fake_redis


class FakeLLM:
    """Pretends to be Groq.

    Set `understanding` (a dictionary) to control what the 'understand' step receives.
    Set `answer` to a text, or to a function that receives the messages and returns text.
    Every call is saved in `calls` so tests can look at what was sent."""

    def __init__(self):
        self.understanding = {"intent": "other", "reply": "Hello!"}
        self.answer = "Here is my answer."
        self.calls = []

    def __call__(self, messages, json_mode=False):
        self.calls.append({"messages": messages, "json_mode": json_mode})
        if json_mode:
            if isinstance(self.understanding, str):
                return self.understanding  # lets a test return broken JSON on purpose
            return json.dumps(self.understanding)
        return self.answer(messages) if callable(self.answer) else self.answer


@pytest.fixture
def fake_llm(monkeypatch):
    fake = FakeLLM()
    monkeypatch.setattr("app.agent.llm.ask_llm", fake)
    return fake
