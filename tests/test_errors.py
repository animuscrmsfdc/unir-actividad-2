import pytest

from tests.helpers import (
    FAILED_BODY,
    FILTER_BODY,
    auth_error,
    bad_request,
    connection_error,
    make_response,
    rate_limit_error,
    server_error,
    timeout_error,
)

CASES = [
    pytest.param(
        timeout_error,
        504,
        {"detail": "The language model request timed out"},
        id="ac43-timeout",
    ),
    pytest.param(
        rate_limit_error,
        429,
        {"detail": "The language model is rate limited, try again later"},
        id="ac44-rate-limit",
    ),
    pytest.param(
        lambda: bad_request("content_filter", None),
        400,
        FILTER_BODY,
        id="ac45-content-filter",
    ),
    pytest.param(connection_error, 502, FAILED_BODY, id="ac47-connection"),
    pytest.param(server_error, 502, FAILED_BODY, id="ac49-server-error"),
]


@pytest.mark.parametrize("factory,status,body", CASES)
def test_provider_errors_are_mapped(client, fake, factory, status, body):
    # AC-43 to AC-45, AC-47, AC-49
    fake.outcomes = [factory()]
    response = client.post("/chat", json={"message": "Hi"})
    assert response.status_code == status
    assert response.json() == body


def test_ac46_content_filter_finish(client, fake):
    # AC-46
    fake.default = make_response(finish_reason="content_filter")
    response = client.post("/chat", json={"message": "Hi"})
    assert response.status_code == 400
    assert response.json() == FILTER_BODY
    stats = client.get("/chat/stats").json()
    assert stats == {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}


def test_ac48_generic_bad_request(client, fake):
    # AC-48
    fake.outcomes = [bad_request("invalid_prompt", None)]
    response = client.post("/chat", json={"message": "Hi"})
    assert response.status_code == 502
    assert response.json() == FAILED_BODY
    assert len(fake.calls) == 1


def test_ac50_no_secret_leak(client, fake):
    # AC-50
    fake.outcomes = [auth_error("https://secret.example/key-123")]
    response = client.post("/chat", json={"message": "Hi"})
    assert response.status_code == 502
    assert response.json() == FAILED_BODY
    assert "secret.example" not in response.text
    assert "key-123" not in response.text
