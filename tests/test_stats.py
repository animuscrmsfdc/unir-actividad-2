import logging

from tests.helpers import log_messages, make_response, timeout_error


def test_ac36_stats_start_at_zero(client):
    # AC-36
    response = client.get("/chat/stats")
    assert response.status_code == 200
    assert response.json() == {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
    }


def test_ac37_stats_after_one_call(client):
    # AC-37
    assert client.post("/chat", json={"message": "Hi"}).status_code == 200
    response = client.get("/chat/stats")
    assert response.status_code == 200
    assert response.json() == {
        "prompt_tokens": 10,
        "completion_tokens": 5,
        "total_tokens": 15,
    }


def test_ac38_stats_accumulate(client, fake):
    # AC-38
    fake.outcomes = [make_response(usage=(10, 5, 15)), make_response(usage=(20, 8, 28))]
    assert client.post("/chat", json={"message": "Hi"}).status_code == 200
    assert client.post("/chat", json={"message": "Again"}).status_code == 200
    response = client.get("/chat/stats")
    assert response.status_code == 200
    assert response.json() == {
        "prompt_tokens": 30,
        "completion_tokens": 13,
        "total_tokens": 43,
    }


def test_ac40_failures_do_not_count(client, fake):
    # AC-40
    fake.outcomes = [timeout_error()]
    assert client.post("/chat", json={"message": "Hi"}).status_code == 504
    assert client.post("/chat", json={}).status_code == 422
    response = client.get("/chat/stats")
    assert response.status_code == 200
    assert response.json() == {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
    }


def test_ac41_token_log(client, caplog):
    # AC-41
    caplog.set_level(logging.INFO)
    response = client.post("/chat", json={"message": "secret-prompt-text"})
    assert response.status_code == 200
    assert log_messages(caplog, "llm_service") == [
        "llm_call prompt_tokens=10 completion_tokens=5 total_tokens=15"
    ]
    for record in caplog.records:
        text = record.getMessage()
        assert "secret-prompt-text" not in text
        assert "Hello!" not in text
