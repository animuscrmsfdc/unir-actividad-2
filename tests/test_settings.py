import logging
import os
import subprocess
import sys
from pathlib import Path

import pytest

import settings
from tests.helpers import PROVIDER_VARIABLES, TUNABLES, log_messages

ROOT = Path(__file__).resolve().parent.parent

TIMEOUT_MESSAGE = "LLM_TIMEOUT_SECONDS must be a number greater than 0"
CAP_MESSAGE = "LLM_MAX_COMPLETION_TOKENS_CAP must be an integer greater than or equal to 1"
DEFAULT_TOKENS_MESSAGE = (
    "LLM_DEFAULT_MAX_COMPLETION_TOKENS must be an integer between 1 and "
    "LLM_MAX_COMPLETION_TOKENS_CAP"
)
EFFORT_MESSAGE = (
    "LLM_DEFAULT_REASONING_EFFORT must be one of: none, minimal, low, medium, high, xhigh"
)
RETRIES_MESSAGE = "LLM_MAX_RETRIES must be an integer greater than or equal to 0"

INVALID = [
    pytest.param("LLM_TIMEOUT_SECONDS", "abc", TIMEOUT_MESSAGE, id="ac83-timeout-text"),
    pytest.param("LLM_TIMEOUT_SECONDS", "0", TIMEOUT_MESSAGE, id="ac84-timeout-zero"),
    pytest.param("LLM_TIMEOUT_SECONDS", "-5", TIMEOUT_MESSAGE, id="ac85-timeout-negative"),
    pytest.param(
        "LLM_DEFAULT_MAX_COMPLETION_TOKENS",
        "16001",
        DEFAULT_TOKENS_MESSAGE,
        id="ac86-default-above-cap",
    ),
    pytest.param(
        "LLM_DEFAULT_MAX_COMPLETION_TOKENS",
        "0",
        DEFAULT_TOKENS_MESSAGE,
        id="ac87-default-zero",
    ),
    pytest.param("LLM_MAX_COMPLETION_TOKENS_CAP", "0", CAP_MESSAGE, id="ac88-cap-zero"),
    pytest.param(
        "LLM_DEFAULT_REASONING_EFFORT", "extreme", EFFORT_MESSAGE, id="ac89-effort"
    ),
    pytest.param("LLM_MAX_RETRIES", "-1", RETRIES_MESSAGE, id="ac90-retries-negative"),
    pytest.param("LLM_MAX_RETRIES", "1.5", RETRIES_MESSAGE, id="ac91-retries-decimal"),
]


@pytest.mark.parametrize("name,value,message", INVALID)
def test_invalid_settings_raise(monkeypatch, name, value, message):
    # AC-83 to AC-91
    monkeypatch.setenv(name, value)
    with pytest.raises(settings.SettingsError) as exc:
        settings.load()
    assert str(exc.value) == message


def test_ac92_invalid_value_stops_startup():
    # AC-92
    env = {k: v for k, v in os.environ.items() if k not in PROVIDER_VARIABLES}
    for name in TUNABLES:
        env[name] = ""
    env["LLM_TIMEOUT_SECONDS"] = "abc"
    result = subprocess.run(
        [sys.executable, "-c", "import main"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode != 0
    assert TIMEOUT_MESSAGE in result.stderr


def assert_defaults(result):
    assert result is not None
    assert result.timeout_seconds == 60
    assert result.default_max_completion_tokens == 2000
    assert result.max_completion_tokens_cap == 16000
    assert result.default_reasoning_effort == "none"
    assert result.max_retries == 3


def test_ac93_defaults():
    # AC-93
    assert_defaults(settings.load())


def test_ac94_empty_values_take_defaults(monkeypatch):
    # AC-94
    for name in TUNABLES:
        monkeypatch.setenv(name, "")
    assert_defaults(settings.load())


def test_ac101_startup_log(caplog):
    # AC-101
    caplog.set_level(logging.INFO)
    settings.load()
    expected = (
        "settings timeout_seconds=60.0 default_max_completion_tokens=2000 "
        "max_completion_tokens_cap=16000 default_reasoning_effort=none max_retries=3"
    )
    assert log_messages(caplog, "settings") == [expected]
    for record in caplog.records:
        text = record.getMessage()
        assert "test-key" not in text
        assert "example.openai.azure.com" not in text
        assert "gpt-6-luna" not in text


def test_ac102_failed_reload_keeps_settings(client, fake, monkeypatch):
    # AC-102
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", "abc")
    with pytest.raises(settings.SettingsError) as exc:
        settings.load()
    assert str(exc.value) == TIMEOUT_MESSAGE
    response = client.post("/chat", json={"message": "Hi"})
    assert response.status_code == 200
    assert fake.calls[0]["max_completion_tokens"] == 2000
