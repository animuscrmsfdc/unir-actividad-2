import pytest

import settings
from tests.helpers import history

INVALID_BODIES = [
    pytest.param({}, id="ac08-missing-message"),
    pytest.param({"message": ""}, id="ac09-empty-message"),
    pytest.param({"message": "   "}, id="ac10-blank-message"),
    pytest.param({"message": "x" * 2001}, id="ac11-long-message"),
    pytest.param({"message": 123}, id="ac13-message-int"),
    pytest.param({"message": "Hi", "model": "gpt-4o"}, id="ac14-model-field"),
    pytest.param({"message": "Hi", "max_tokens": 100}, id="ac15-max-tokens-field"),
    pytest.param({"message": "Hi", "history": history(21)}, id="ac17-history-21"),
    pytest.param(
        {"message": "Hi", "history": [{"role": "system", "content": "x"}]},
        id="ac18-role-system",
    ),
    pytest.param(
        {"message": "Hi", "history": [{"role": "developer", "content": "x"}]},
        id="ac19-role-developer",
    ),
    pytest.param(
        {"message": "Hi", "history": [{"role": "user", "content": ""}]},
        id="ac20-empty-content",
    ),
    pytest.param(
        {"message": "Hi", "history": [{"role": "user", "content": "x" * 2001}]},
        id="ac21-long-content",
    ),
    pytest.param(
        {"message": "Hi", "history": [{"role": "user"}]}, id="ac22-no-content"
    ),
    pytest.param(
        {
            "message": "Hi",
            "history": [{"role": "user", "content": "x", "extra": 1}],
        },
        id="ac23-extra-item-field",
    ),
    pytest.param({"message": "Hi", "temperature": 2.1}, id="ac24-temperature-high"),
    pytest.param({"message": "Hi", "temperature": -0.1}, id="ac25-temperature-low"),
    pytest.param({"message": "Hi", "top_p": 1.1}, id="ac26-top-p-high"),
    pytest.param({"message": "Hi", "top_p": -0.1}, id="ac27-top-p-low"),
    pytest.param(
        {"message": "Hi", "max_completion_tokens": 16001}, id="ac28-tokens-above-cap"
    ),
    pytest.param(
        {"message": "Hi", "max_completion_tokens": 0}, id="ac29-tokens-zero"
    ),
    pytest.param(
        {"message": "Hi", "reasoning_effort": "extreme"}, id="ac57-effort-unknown"
    ),
    pytest.param({"message": None}, id="ac35-message-null"),
    pytest.param({"message": "Hi", "history": None}, id="ac35-history-null"),
]


@pytest.mark.parametrize("body", INVALID_BODIES)
def test_invalid_bodies_give_422(client, fake, body):
    # AC-08 to AC-11, AC-13 to AC-15, AC-17 to AC-29, AC-35, AC-57
    response = client.post("/chat", json=body)
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)
    assert fake.calls == []


VALID_BODIES = [
    pytest.param({"message": "x" * 2000}, id="ac12-message-2000"),
    pytest.param({"message": "Hi", "history": history(20)}, id="ac16-history-20"),
    pytest.param(
        {"message": "Hi", "max_completion_tokens": 16000}, id="ac30-tokens-cap"
    ),
]


@pytest.mark.parametrize("body", VALID_BODIES)
def test_boundary_bodies_give_200(client, fake, body):
    # AC-12, AC-16, AC-30
    response = client.post("/chat", json=body)
    assert response.status_code == 200
    assert response.json()["response"] == "Hello!"
    assert len(fake.calls) == 1


def test_ac30_cap_value_is_forwarded(client, fake):
    # AC-30
    response = client.post(
        "/chat", json={"message": "Hi", "max_completion_tokens": 16000}
    )
    assert response.status_code == 200
    assert fake.calls[0]["max_completion_tokens"] == 16000


def test_ac95_value_above_custom_cap_gives_422(client, fake, monkeypatch):
    # AC-95
    monkeypatch.setenv("LLM_MAX_COMPLETION_TOKENS_CAP", "500")
    monkeypatch.setenv("LLM_DEFAULT_MAX_COMPLETION_TOKENS", "100")
    settings.load()
    response = client.post(
        "/chat", json={"message": "Hi", "max_completion_tokens": 501}
    )
    assert response.status_code == 422
    assert fake.calls == []


def test_ac96_value_at_custom_cap_gives_200(client, fake, monkeypatch):
    # AC-96
    monkeypatch.setenv("LLM_MAX_COMPLETION_TOKENS_CAP", "500")
    monkeypatch.setenv("LLM_DEFAULT_MAX_COMPLETION_TOKENS", "100")
    settings.load()
    response = client.post(
        "/chat", json={"message": "Hi", "max_completion_tokens": 500}
    )
    assert response.status_code == 200
    assert fake.calls[0]["max_completion_tokens"] == 500
