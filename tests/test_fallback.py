import logging

import pytest

import llm_service
import settings
from tests.helpers import (
    DEFAULT_BODY,
    FAILED_BODY,
    FILTER_BODY,
    PERSONA,
    bad_request,
    log_messages,
    unsupported,
)


def test_ac60_drop_reasoning_effort(client, fake):
    # AC-60
    fake.outcomes = [unsupported("reasoning_effort")]
    response = client.post("/chat", json={"message": "Hi"})
    assert response.status_code == 200
    assert response.json() == DEFAULT_BODY
    assert len(fake.calls) == 2
    assert "reasoning_effort" not in fake.calls[1]
    assert fake.calls[1]["max_completion_tokens"] == 2000
    assert fake.calls[1]["messages"] == fake.calls[0]["messages"]


def test_ac61_drop_temperature(client, fake):
    # AC-61
    fake.outcomes = [unsupported("temperature", "unsupported_parameter")]
    response = client.post("/chat", json={"message": "Hi", "temperature": 0.7})
    assert response.status_code == 200
    assert len(fake.calls) == 2
    assert "temperature" not in fake.calls[1]
    assert fake.calls[1]["reasoning_effort"] == "none"


def test_ac62_drop_top_p(client, fake):
    # AC-62
    fake.outcomes = [unsupported("top_p", "unsupported_parameter")]
    response = client.post("/chat", json={"message": "Hi", "top_p": 0.9})
    assert response.status_code == 200
    assert len(fake.calls) == 2
    assert "top_p" not in fake.calls[1]


def test_ac63_max_tokens_replacement(client, fake):
    # AC-63
    fake.outcomes = [unsupported("max_completion_tokens", "unsupported_parameter")]
    body = {"message": "Hi", "max_completion_tokens": 300}
    response = client.post("/chat", json=body)
    assert response.status_code == 200
    assert len(fake.calls) == 2
    assert fake.calls[1]["max_tokens"] == 300
    assert "max_completion_tokens" not in fake.calls[1]


def test_ac64_developer_role_to_system(client, fake):
    # AC-64
    fake.outcomes = [unsupported("messages[0].role")]
    response = client.post(
        "/chat",
        json={"message": "Hi", "history": [{"role": "user", "content": "First"}]},
    )
    assert response.status_code == 200
    assert len(fake.calls) == 2
    first = fake.calls[0]["messages"]
    second = fake.calls[1]["messages"]
    assert second[0] == {"role": "system", "content": PERSONA}
    assert second[1:] == first[1:]


def test_ac65_retry_cap_default(client, fake):
    # AC-65
    fake.outcomes = [
        unsupported("reasoning_effort"),
        unsupported("temperature"),
        unsupported("top_p"),
        unsupported("max_completion_tokens"),
    ]
    body = {"message": "Hi", "temperature": 0.7, "top_p": 0.9}
    response = client.post("/chat", json=body)
    assert response.status_code == 502
    assert response.json() == FAILED_BODY
    assert len(fake.calls) == 4


def test_ac66_no_repeat_adjustment(client, fake):
    # AC-66
    fake.outcomes = [unsupported("reasoning_effort"), unsupported("reasoning_effort")]
    response = client.post("/chat", json={"message": "Hi"})
    assert response.status_code == 502
    assert response.json() == FAILED_BODY
    assert len(fake.calls) == 2


def test_ac67_cache_across_requests(client, fake):
    # AC-67
    fake.outcomes = [unsupported("reasoning_effort")]
    assert client.post("/chat", json={"message": "Hi"}).status_code == 200
    assert client.post("/chat", json={"message": "Again"}).status_code == 200
    assert len(fake.calls) == 3
    assert "reasoning_effort" not in fake.calls[2]


def test_ac68_reset_clears_cache(client, fake):
    # AC-68
    fake.outcomes = [unsupported("reasoning_effort")]
    assert client.post("/chat", json={"message": "Hi"}).status_code == 200
    assert client.post("/chat", json={"message": "Again"}).status_code == 200
    assert len(fake.calls) == 3
    llm_service.reset()
    llm_service.configure(fake)
    assert client.post("/chat", json={"message": "Hi"}).status_code == 200
    assert len(fake.calls) == 4
    assert fake.calls[3]["reasoning_effort"] == "none"


def test_ac69_adjustment_log(client, fake, caplog):
    # AC-69
    caplog.set_level(logging.WARNING)
    fake.outcomes = [unsupported("reasoning_effort")]
    response = client.post("/chat", json={"message": "secret-prompt-text"})
    assert response.status_code == 200
    assert log_messages(caplog, "llm_service", "WARNING") == [
        "llm_adjustment parameter=reasoning_effort"
    ]
    for record in caplog.records:
        text = record.getMessage()
        assert "secret-prompt-text" not in text
        assert "secret-provider-text" not in text
        assert "Hello!" not in text
    assert set(response.json()) == {"response", "tokens_used", "model"}


def test_ac70_other_param_not_retried(client, fake):
    # AC-70
    fake.outcomes = [unsupported("stop", "unsupported_parameter")]
    response = client.post("/chat", json={"message": "Hi"})
    assert response.status_code == 502
    assert response.json() == FAILED_BODY
    assert len(fake.calls) == 1


def test_ac71_absent_param_not_retried(client, fake):
    # AC-71
    fake.outcomes = [unsupported("temperature", "unsupported_parameter")]
    response = client.post("/chat", json={"message": "Hi"})
    assert response.status_code == 502
    assert response.json() == FAILED_BODY
    assert len(fake.calls) == 1


def test_ac72_filter_after_adjustment(client, fake):
    # AC-72
    fake.outcomes = [unsupported("reasoning_effort"), bad_request("content_filter", None)]
    response = client.post("/chat", json={"message": "Hi"})
    assert response.status_code == 400
    assert response.json() == FILTER_BODY
    assert len(fake.calls) == 2


def test_ac73_failed_attempt_not_counted(client, fake, caplog):
    # AC-73
    caplog.set_level(logging.INFO)
    fake.outcomes = [unsupported("reasoning_effort")]
    assert client.post("/chat", json={"message": "Hi"}).status_code == 200
    stats = client.get("/chat/stats").json()
    assert stats == {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}
    calls = [m for m in log_messages(caplog, "llm_service") if m.startswith("llm_call")]
    assert len(calls) == 1


def test_ac99_retry_cap_one(client, fake, monkeypatch):
    # AC-99
    monkeypatch.setenv("LLM_MAX_RETRIES", "1")
    settings.load()
    fake.outcomes = [unsupported("reasoning_effort"), unsupported("temperature")]
    response = client.post("/chat", json={"message": "Hi", "temperature": 0.7})
    assert response.status_code == 502
    assert response.json() == FAILED_BODY
    assert len(fake.calls) == 2


def test_ac100_retry_cap_zero(client, fake, monkeypatch):
    # AC-100
    monkeypatch.setenv("LLM_MAX_RETRIES", "0")
    settings.load()
    fake.outcomes = [unsupported("reasoning_effort")]
    response = client.post("/chat", json={"message": "Hi"})
    assert response.status_code == 502
    assert response.json() == FAILED_BODY
    assert len(fake.calls) == 1


@pytest.mark.parametrize(
    "param", ["reasoning_effort", "temperature", "top_p", "max_completion_tokens"]
)
def test_ac69_adjustment_names(client, fake, caplog, param):
    # AC-69
    caplog.set_level(logging.WARNING)
    fake.outcomes = [unsupported(param)]
    body = {"message": "Hi", "temperature": 0.5, "top_p": 0.5}
    assert client.post("/chat", json=body).status_code == 200
    assert log_messages(caplog, "llm_service", "WARNING") == [
        f"llm_adjustment parameter={param}"
    ]
