import settings
from tests.helpers import PROVIDER_VARIABLES

ENDPOINT = "https://example.openai.azure.com/openai/v1"


def test_ac51_no_provider_configured(client, unconfigured):
    # AC-51
    response = client.post("/chat", json={"message": "Hi"})
    assert response.status_code == 503
    assert response.json() == {"detail": "The language model is not configured"}


def test_ac52_azure_client(client, fake, unconfigured, openai_calls, monkeypatch):
    # AC-52
    monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", ENDPOINT)
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "azure-key")
    monkeypatch.setenv("AZURE_OPENAI_DEPLOYMENT", "my-deployment")
    response = client.post("/chat", json={"message": "Hi"})
    assert response.status_code == 200
    assert len(openai_calls) == 1
    assert openai_calls[0]["base_url"] == ENDPOINT
    assert openai_calls[0]["api_key"] == "azure-key"
    assert fake.calls[0]["model"] == "my-deployment"


def test_ac53_openai_client(client, fake, unconfigured, openai_calls, monkeypatch):
    # AC-53
    monkeypatch.setenv("OPENAI_API_KEY", "openai-key")
    monkeypatch.setenv("OPENAI_MODEL", "gpt-5-mini")
    response = client.post("/chat", json={"message": "Hi"})
    assert response.status_code == 200
    assert len(openai_calls) == 1
    assert openai_calls[0]["api_key"] == "openai-key"
    assert "base_url" not in openai_calls[0]
    assert fake.calls[0]["model"] == "gpt-5-mini"


def test_ac54_azure_wins(client, fake, unconfigured, openai_calls, monkeypatch):
    # AC-54
    monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", ENDPOINT)
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "azure-key")
    monkeypatch.setenv("AZURE_OPENAI_DEPLOYMENT", "my-deployment")
    monkeypatch.setenv("OPENAI_API_KEY", "openai-key")
    monkeypatch.setenv("OPENAI_MODEL", "gpt-5-mini")
    response = client.post("/chat", json={"message": "Hi"})
    assert response.status_code == 200
    assert len(openai_calls) == 1
    assert openai_calls[0]["base_url"] == ENDPOINT


def test_ac55_default_timeout(client, fake, unconfigured, openai_calls, monkeypatch):
    # AC-55
    monkeypatch.setenv("OPENAI_API_KEY", "openai-key")
    monkeypatch.setenv("OPENAI_MODEL", "gpt-5-mini")
    response = client.post("/chat", json={"message": "Hi"})
    assert response.status_code == 200
    assert len(openai_calls) == 1
    assert openai_calls[0]["timeout"] == 60


def test_ac80_timeout_from_settings(client, fake, openai_calls, monkeypatch):
    # AC-80
    import llm_service

    for name in PROVIDER_VARIABLES:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "openai-key")
    monkeypatch.setenv("OPENAI_MODEL", "gpt-5-mini")
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", "120")
    settings.load()
    llm_service.reset()
    response = client.post("/chat", json={"message": "Hi"})
    assert response.status_code == 200
    assert len(openai_calls) == 1
    assert openai_calls[0]["timeout"] == 120
