import logging

from tests.helpers import MISSING, log_messages, make_response


def test_ac42_content_none(client, fake):
    # AC-42
    fake.default = make_response(content=None)
    response = client.post("/chat", json={"message": "Hi"})
    assert response.status_code == 200
    assert response.json()["response"] == ""


def test_ac74_usage_none(client, fake, caplog):
    # AC-74
    caplog.set_level(logging.INFO)
    fake.default = make_response(usage=None)
    response = client.post("/chat", json={"message": "Hi"})
    assert response.status_code == 200
    assert response.json()["tokens_used"] == 0
    stats = client.get("/chat/stats").json()
    assert stats == {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
    assert log_messages(caplog, "llm_service") == [
        "llm_call prompt_tokens=0 completion_tokens=0 total_tokens=0"
    ]


def test_ac75_usage_missing(client, fake):
    # AC-75
    fake.default = make_response(usage=MISSING)
    response = client.post("/chat", json={"message": "Hi"})
    assert response.status_code == 200
    assert response.json()["tokens_used"] == 0


def test_ac76_content_not_string(client, fake):
    # AC-76
    fake.default = make_response(content=["not", "text"])
    response = client.post("/chat", json={"message": "Hi"})
    assert response.status_code == 200
    assert response.json()["response"] == ""


def test_ac77_refusal_warning(client, fake, caplog):
    # AC-77
    caplog.set_level(logging.WARNING)
    fake.default = make_response(
        content=None, refusal="secret-refusal-text", finish_reason="stop"
    )
    response = client.post("/chat", json={"message": "Hi"})
    assert response.status_code == 200
    assert response.json()["response"] == ""
    assert log_messages(caplog, "llm_service", "WARNING") == [
        "llm_empty_response reason=refusal"
    ]
    for record in caplog.records:
        assert "secret-refusal-text" not in record.getMessage()


def test_ac78_length_warning(client, fake, caplog):
    # AC-78
    caplog.set_level(logging.WARNING)
    fake.default = make_response(content="", finish_reason="length")
    response = client.post("/chat", json={"message": "Hi"})
    assert response.status_code == 200
    assert response.json()["response"] == ""
    assert log_messages(caplog, "llm_service", "WARNING") == [
        "llm_empty_response reason=length"
    ]
    stats = client.get("/chat/stats").json()
    assert stats == {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}


def test_ac79_model_missing(client, fake):
    # AC-79
    fake.default = make_response(model=None)
    response = client.post("/chat", json={"message": "Hi"})
    assert response.status_code == 200
    assert response.json()["model"] == "gpt-6-luna"
