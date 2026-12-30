import copy
from types import SimpleNamespace

import httpx
import openai

PERSONA = (
    "You are a helpful assistant. Answer clearly and concisely, "
    "in the same language as the user's last message."
)
MISSING = object()
TUNABLES = (
    "LLM_TIMEOUT_SECONDS",
    "LLM_DEFAULT_MAX_COMPLETION_TOKENS",
    "LLM_MAX_COMPLETION_TOKENS_CAP",
    "LLM_DEFAULT_REASONING_EFFORT",
    "LLM_MAX_RETRIES",
)
PROVIDER_VARIABLES = (
    "AZURE_OPENAI_ENDPOINT",
    "AZURE_OPENAI_API_KEY",
    "AZURE_OPENAI_DEPLOYMENT",
    "OPENAI_API_KEY",
    "OPENAI_MODEL",
)
DEFAULT_BODY = {"response": "Hello!", "tokens_used": 15, "model": "gpt-6-luna-test"}
FAILED_BODY = {"detail": "The language model request failed"}
FILTER_BODY = {"detail": "The request was rejected by the content filter"}


def make_response(
    content="Hello!",
    model="gpt-6-luna-test",
    refusal=None,
    finish_reason="stop",
    usage=(10, 5, 15),
):
    message = SimpleNamespace(content=content, refusal=refusal)
    choice = SimpleNamespace(message=message, finish_reason=finish_reason)
    response = SimpleNamespace(model=model, choices=[choice])
    if usage is None:
        response.usage = None
    elif usage is not MISSING:
        response.usage = SimpleNamespace(
            prompt_tokens=usage[0],
            completion_tokens=usage[1],
            total_tokens=usage[2],
        )
    return response


class FakeClient:
    def __init__(self):
        self.calls = []
        self.outcomes = []
        self.default = make_response()
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        self.calls.append(copy.deepcopy(kwargs))
        if self.outcomes:
            outcome = self.outcomes.pop(0)
            if isinstance(outcome, BaseException):
                raise outcome
            return outcome
        return self.default


def _request():
    return httpx.Request("POST", "https://example.invalid")


def _response(status):
    return httpx.Response(status, request=_request())


def bad_request(code, param, message="secret-provider-text"):
    return openai.BadRequestError(
        message,
        response=_response(400),
        body={"code": code, "param": param, "message": message},
    )


def unsupported(param, code="unsupported_value"):
    return bad_request(code, param)


def timeout_error():
    return openai.APITimeoutError(request=_request())


def rate_limit_error():
    return openai.RateLimitError("rate", response=_response(429), body=None)


def connection_error():
    return openai.APIConnectionError(request=_request())


def server_error():
    return openai.InternalServerError("boom", response=_response(500), body=None)


def auth_error(message="bad key"):
    return openai.AuthenticationError(message, response=_response(401), body=None)


def history(count):
    return [
        {"role": "user" if index % 2 == 0 else "assistant", "content": f"m{index}"}
        for index in range(count)
    ]


def log_messages(caplog, name, level=None):
    return [
        record.getMessage()
        for record in caplog.records
        if record.name == name and (level is None or record.levelname == level)
    ]
