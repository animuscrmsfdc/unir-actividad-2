import pytest

import settings
from tests.helpers import DEFAULT_BODY, PERSONA, make_response


def test_ac01_default_response(client, fake):
    # AC-01
    response = client.post("/chat", json={"message": "Hi"})
    assert response.status_code == 200
    assert response.json() == DEFAULT_BODY


def test_ac02_history_order(client, fake):
    # AC-02
    body = {
        "message": "Second",
        "history": [
            {"role": "user", "content": "First"},
            {"role": "assistant", "content": "Answer"},
        ],
    }
    response = client.post("/chat", json=body)
    assert response.status_code == 200
    messages = fake.calls[0]["messages"]
    assert [m["role"] for m in messages] == ["developer", "user", "assistant", "user"]
    assert [m["content"] for m in messages[1:]] == ["First", "Answer", "Second"]


def test_ac03_persona_message(client, fake):
    # AC-03
    response = client.post("/chat", json={"message": "Hi"})
    assert response.status_code == 200
    messages = fake.calls[0]["messages"]
    assert messages[0] == {"role": "developer", "content": PERSONA}
    assert len(messages) == 2


def test_ac04_default_parameters(client, fake):
    # AC-04
    response = client.post("/chat", json={"message": "Hi"})
    assert response.status_code == 200
    kwargs = fake.calls[0]
    assert kwargs["max_completion_tokens"] == 2000
    assert kwargs["reasoning_effort"] == "none"
    for name in ("temperature", "top_p", "max_tokens", "stream"):
        assert name not in kwargs


def test_ac05_explicit_parameters(client, fake):
    # AC-05
    body = {
        "message": "Hi",
        "temperature": 0.7,
        "top_p": 0.9,
        "max_completion_tokens": 300,
    }
    response = client.post("/chat", json=body)
    assert response.status_code == 200
    kwargs = fake.calls[0]
    assert kwargs["temperature"] == 0.7
    assert kwargs["top_p"] == 0.9
    assert kwargs["max_completion_tokens"] == 300
    assert kwargs["reasoning_effort"] == "none"


def test_ac06_reasoning_effort_low(client, fake):
    # AC-06
    response = client.post("/chat", json={"message": "Hi", "reasoning_effort": "low"})
    assert response.status_code == 200
    kwargs = fake.calls[0]
    assert kwargs["reasoning_effort"] == "low"
    assert "temperature" not in kwargs
    assert "top_p" not in kwargs


def test_ac07_model_is_deployment(client, fake):
    # AC-07
    response = client.post("/chat", json={"message": "Hi"})
    assert response.status_code == 200
    assert fake.calls[0]["model"] == "gpt-6-luna"


def test_ac35_null_reasoning_effort_uses_default(client, fake):
    # AC-35
    body = {"message": "Hi", "temperature": 0.5, "reasoning_effort": None}
    response = client.post("/chat", json=body)
    assert response.status_code == 200
    kwargs = fake.calls[0]
    assert kwargs["temperature"] == 0.5
    assert kwargs["reasoning_effort"] == "none"


@pytest.mark.parametrize("effort", ["minimal", "xhigh"])
def test_ac32_ac56_reasoning_effort_values(client, fake, effort):
    # AC-32, AC-56
    response = client.post("/chat", json={"message": "Hi", "reasoning_effort": effort})
    assert response.status_code == 200
    assert fake.calls[0]["reasoning_effort"] == effort


def test_ac58_temperature_with_medium_effort(client, fake):
    # AC-58
    body = {"message": "Hi", "temperature": 0.5, "reasoning_effort": "medium"}
    response = client.post("/chat", json=body)
    assert response.status_code == 200
    assert fake.calls[0]["temperature"] == 0.5
    assert fake.calls[0]["reasoning_effort"] == "medium"


def test_ac59_top_p_with_high_effort(client, fake):
    # AC-59
    body = {"message": "Hi", "top_p": 0.5, "reasoning_effort": "high"}
    response = client.post("/chat", json=body)
    assert response.status_code == 200
    assert fake.calls[0]["top_p"] == 0.5
    assert fake.calls[0]["reasoning_effort"] == "high"


def test_ac97_default_max_completion_tokens_from_settings(client, fake, monkeypatch):
    # AC-97
    monkeypatch.setenv("LLM_DEFAULT_MAX_COMPLETION_TOKENS", "800")
    settings.load()
    response = client.post("/chat", json={"message": "Hi"})
    assert response.status_code == 200
    assert fake.calls[0]["max_completion_tokens"] == 800


def test_ac98_default_reasoning_effort_from_settings(client, fake, monkeypatch):
    # AC-98
    monkeypatch.setenv("LLM_DEFAULT_REASONING_EFFORT", "low")
    settings.load()
    response = client.post("/chat", json={"message": "Hi"})
    assert response.status_code == 200
    assert fake.calls[0]["reasoning_effort"] == "low"


def test_ac39_tokens_used_is_total_tokens(client, fake):
    # AC-39
    fake.default = make_response(usage=(20, 8, 28))
    response = client.post("/chat", json={"message": "Hi"})
    assert response.status_code == 200
    assert response.json()["tokens_used"] == 28
