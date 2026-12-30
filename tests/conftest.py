import os

import pytest
from fastapi.testclient import TestClient

from tests.helpers import PROVIDER_VARIABLES, TUNABLES, FakeClient

for _name in TUNABLES:
    os.environ[_name] = ""


@pytest.fixture
def client():
    from main import app

    return TestClient(app)


@pytest.fixture
def fake():
    return FakeClient()


@pytest.fixture(autouse=True)
def isolated_state(monkeypatch, fake):
    import llm_service
    import settings

    llm_service.reset()
    monkeypatch.setenv(
        "AZURE_OPENAI_ENDPOINT", "https://example.openai.azure.com/openai/v1"
    )
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("AZURE_OPENAI_DEPLOYMENT", "gpt-6-luna")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    for name in TUNABLES:
        monkeypatch.delenv(name, raising=False)
    settings.load()
    llm_service.configure(fake)
    yield
    llm_service.reset()
    monkeypatch.undo()
    settings.load()


@pytest.fixture
def unconfigured(monkeypatch):
    import llm_service

    llm_service.reset()
    for name in PROVIDER_VARIABLES:
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def openai_calls(monkeypatch, fake):
    import llm_service

    calls = []

    class RecordingOpenAI:
        def __new__(cls, *args, **kwargs):
            calls.append(kwargs)
            return fake

    monkeypatch.setattr(llm_service, "OpenAI", RecordingOpenAI, raising=False)
    return calls
