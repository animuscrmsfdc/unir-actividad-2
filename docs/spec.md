# SPEC — Conversational chatbot API (FastAPI + OpenAI-compatible LLM)

**Version:** 1.2
**Status:** Draft
**Last updated:** 2026-12-30

## 1. Goal

A REST API that lets a client hold a conversation with a language model through the `openai` SDK. The model is a recent OpenAI chat model (gpt-5 family, `gpt-6-luna` and similar) deployed in Azure AI Foundry or served by the direct OpenAI API. The model is selected only through environment variables; the client of the API cannot choose it. It exposes one chat endpoint and one endpoint with the accumulated token consumption of the session, so the client can study token cost and the effect of the model parameters. Source: `docs/client_request.md` (Module 3, Deliverable 2). `gpt-4` and older models are not supported.

## 2. Scope

### Included

- `POST /chat`: one conversation turn. The server is stateless; the client sends the previous turns in `history`.
- `GET /chat/stats`: accumulated `prompt_tokens`, `completion_tokens` and `total_tokens` since the process started.
- Per-call token log on the console (counts only).
- Provider selection and credentials from environment variables loaded with `python-dotenv`.
- Compatibility with recent OpenAI models: tolerant input limits, a provider-parameter fallback (BR-13), tolerant reading of the provider answer (BR-09, BR-11) and tunable limits (timeout, default and maximum `max_completion_tokens`, default `reasoning_effort`, retry cap) read from environment-based settings and validated at startup (BR-14).
- Input limits, error mapping and test contract (sections 4, 5, 6, 8).

### Out of scope

- Authentication, authorization, CORS, security headers, rate limiting of our own API.
- A database or any persistence (the stats counter and the fallback cache are in memory and are lost on restart).
- Server-side conversation history or sessions (history is sent by the client on every call).
- Streaming responses.
- The optional HTML view (Jinja2) and Flask.
- Letting the client choose the model, deployment or endpoint.
- Models of the `gpt-4` generation or older (not tested, not guaranteed).
- Telling the client of the API which parameters were dropped by the fallback (log only).
- Retrying on rate limit, timeout, connection or 5xx errors (only BR-13 retries exist).
- Per-user stats, restart-surviving stats, resetting stats through the API.
- Writing the README, captures, token table and cost estimate (done by the human with live credentials; section 10, NFR-07).
- Anything else not listed in section 2 "Included".

## 3. Stack

- Python 3.13 (3.14 allowed by the client), FastAPI, Pydantic v2.
- `openai` SDK (plain `OpenAI` client for both providers, see A5), `python-dotenv`.
- Tests: pytest + `TestClient`, with the LLM client replaced by a fake (never a real provider call).
- Dependencies unpinned: `requirements.txt` = `fastapi[standard]`, `openai`, `python-dotenv`; `requirements-dev.txt` adds `pytest`, `mypy`, `ruff`.
- Persistence: none (process memory only).

## 4. Data model

The **input** models and the **output** models are separate: input models are strict (`extra="forbid"`, limits) to protect token spend and the assistant definition; output models expose only the fields the client needs and never provider internals.

### Enums

`reasoning_effort` allowlist (lowercase): `none`, `minimal`, `low`, `medium`, `high`, `xhigh`. It is a superset of what any single model accepts (see 6.1); whether the configured model accepts the value is decided by the provider and handled by BR-13. Any other value gives 422. Message roles in `history`: `user`, `assistant` only.

### `HistoryMessage` (input, item of `history`)

| Field | Type | Required | Default | Constraints | Description |
|-------|------|----------|---------|-------------|-------------|
| role | str | Yes | — | exactly `user` or `assistant` | Author of the earlier message |
| content | str | Yes | — | 1-2000 characters, at least one non-whitespace character | Text of the earlier message |

Unknown fields in an item give 422.

### `ChatRequest` (input of `POST /chat`)

| Field | Type | Required | Default | Constraints | Description |
|-------|------|----------|---------|-------------|-------------|
| message | str | Yes | — | 1-2000 characters, at least one non-whitespace character | New user message |
| history | list of `HistoryMessage` | No | empty list | at most 20 items | Previous turns, oldest first |
| temperature | float | No | not sent to the model | 0 to 2 inclusive | Sampling temperature (forwarded as is; the provider decides if the model accepts it) |
| top_p | float | No | not sent to the model | 0 to 1 inclusive | Nucleus sampling (forwarded as is; the provider decides if the model accepts it) |
| max_completion_tokens | int | No | `LLM_DEFAULT_MAX_COMPLETION_TOKENS` (2000 if unset) | 1 to `LLM_MAX_COMPLETION_TOKENS_CAP` inclusive (16000 if unset) | Output token limit (includes reasoning tokens) |
| reasoning_effort | str | No | `LLM_DEFAULT_REASONING_EFFORT` (`none` if unset) | allowlist above | Reasoning effort of the model |

The default and the upper limit of `max_completion_tokens` and the default of `reasoning_effort` are not literals: they come from the settings of BR-14, read when the request is validated and handled. The fixed limits (not configurable) are: `message` and `history` content 1-2000 characters, `history` at most 20 items, `temperature` 0-2, `top_p` 0-1.

- Unknown fields give 422 (`extra="forbid"`), so a client cannot send `model`, `max_tokens`, `system`, etc.
- An explicit JSON `null` for `temperature`, `top_p`, `max_completion_tokens` or `reasoning_effort` is treated as "not sent" (default applies). `null` for `message` or `history` gives 422.
- Any combination of `temperature`, `top_p` and `reasoning_effort` is accepted by validation (no 422 for the combination). The values are forwarded and the provider decides (BR-13 handles a rejection).

### `ChatResponse` (output of `POST /chat`)

| Field | Type | Description |
|-------|------|-------------|
| response | str | Assistant answer text, as returned by the provider (empty string if the provider returns no text, BR-11) |
| tokens_used | int | `total_tokens` of this call (D5); 0 if the provider returns no usage (BR-09) |
| model | str | `model` value returned by the provider (the model version string, for example the dated version of the deployed model); if the provider returns none or a non-string, the model name sent (BR-04) |

The response format is the same for every supported model and never reports fallback adjustments.

### `StatsResponse` (output of `GET /chat/stats`)

| Field | Type | Description |
|-------|------|-------------|
| prompt_tokens | int | Sum of `prompt_tokens` of all successful calls |
| completion_tokens | int | Sum of `completion_tokens` (provider value as returned; includes reasoning tokens) |
| total_tokens | int | Sum of `total_tokens` |

### Field name mapping (PDF Spanish to this project)

| PDF | This project |
|-----|--------------|
| `mensaje` | `message` |
| `historial` | `history` |
| `respuesta` | `response` |
| `tokens_usados` | `tokens_used` |
| `modelo` | `model` |
| `max_tokens` | `max_completion_tokens` (D2; `max_tokens` only through the BR-13 fallback) |
| `system` role | `developer` role (D3; `system` only through the BR-13 fallback) |

## 5. API contract

### 5.1 `POST /chat` — One conversation turn

- **Input:** `ChatRequest` (JSON body).
- **Success response:** `200 OK` → `ChatResponse`.
- **Errors:**

| Code | When | Body |
|------|------|------|
| 422 | Any validation failure of section 4 | Standard FastAPI format (`{"detail": [...]}`) |
| 400 | The provider's content filter blocks the prompt or the answer | `{"detail": "The request was rejected by the content filter"}` |
| 429 | The provider reports rate limit | `{"detail": "The language model is rate limited, try again later"}` |
| 502 | Any other provider error (connection error, 5xx, authentication error, bad request not caused by the content filter and not recoverable by BR-13, retries of BR-13 exhausted, any other `openai` API error) | `{"detail": "The language model request failed"}` |
| 503 | No provider is configured (no client configured, no `AZURE_OPENAI_ENDPOINT`, no `OPENAI_API_KEY`) | `{"detail": "The language model is not configured"}` |
| 504 | The provider call exceeds the timeout | `{"detail": "The language model request timed out"}` |

Error bodies (except 422) never contain provider text, exception text, endpoint, deployment or keys.

### 5.2 `GET /chat/stats` — Accumulated tokens

- **Input:** none.
- **Success response:** `200 OK` → `StatsResponse`.
- **Errors:** none defined.

## 6. Business rules

- **BR-01 Stateless:** the server keeps no conversation. The messages sent to the model are built on every call, in this order: one `developer` message with the persona text (BR-02), the `history` items in the given order with their `role` and `content`, and the current `message` as a `user` message.
- **BR-02 Persona (A3, D3):** the instruction message has role `developer` and exactly this text: `You are a helpful assistant. Answer clearly and concisely, in the same language as the user's last message.` Clients cannot override it (`history` rejects any role other than `user` and `assistant`). Only the BR-13 fallback may change its role to `system`; the text never changes.
- **BR-03 Model call parameters (D2):** the first attempt of `chat.completions.create` sends `model`, `messages`, `max_completion_tokens` (request value or the setting `LLM_DEFAULT_MAX_COMPLETION_TOKENS`, 2000 by default) and `reasoning_effort` (request value or the setting `LLM_DEFAULT_REASONING_EFFORT`, `none` by default). It sends `temperature` and `top_p` only when the request carries them, whatever the `reasoning_effort`. It never sends `stream` or any other parameter, and sends `max_tokens` only as the BR-13 replacement of `max_completion_tokens`. Parameters already learned as unsupported (BR-13 cache) are adjusted before the first attempt.
- **BR-04 Model name:** `model` sent to the provider is `AZURE_OPENAI_DEPLOYMENT` when the Azure provider is selected, otherwise `OPENAI_MODEL`. It is read from the environment on each call. Changing the model means changing these variables and restarting; no code change.
- **BR-05 Provider selection (D1):** if `AZURE_OPENAI_ENDPOINT` is set and non-empty, the Azure provider is used (even if OpenAI variables are also set); otherwise the direct OpenAI provider is used if `OPENAI_API_KEY` is set and non-empty; otherwise the API answers 503 (section 5.1).
- **BR-06 Client creation (A5):** both providers use the plain `OpenAI` client. Azure: `base_url` = `AZURE_OPENAI_ENDPOINT` and `api_key` = `AZURE_OPENAI_API_KEY`. OpenAI: `api_key` = `OPENAI_API_KEY`, default base URL. The client is created lazily on the first call (importing the app never requires credentials) and reused. `AZURE_OPENAI_API_VERSION` is documented but not used.
- **BR-07 Timeout (N2, N13):** every provider call has a timeout in seconds, set when the client is created. The value is the setting `LLM_TIMEOUT_SECONDS` of BR-14 (a number greater than 0, 60 when unset or empty). An invalid value never reaches this rule: it stops startup (BR-14); there is no silent fallback. The `openai` timeout exception maps to 504.
- **BR-08 Error mapping (A2):** `openai.APITimeoutError` gives 504; `openai.RateLimitError` gives 429; a content-filter rejection gives 400, detected either as an `openai.BadRequestError` whose error `code` is `content_filter`, or as a successful provider response whose first choice has `finish_reason` `content_filter`; any other `openai.OpenAIError` gives 502. A `BadRequestError` recoverable by BR-13 is retried first; the error of the last attempt is the one mapped by this rule. No broad `except Exception`.
- **BR-09 Token recording (D5, A4):** after every successful call (not a content-filter finish, not an error), the call's `prompt_tokens`, `completion_tokens` and `total_tokens` from the provider `usage` are added to a process-wide in-memory counter. If `usage` is missing or null, or any of its three fields is missing or null, that value counts as 0 and the call still succeeds. Failed calls, failed attempts of BR-13 and requests rejected by validation do not change the counter. `tokens_used` in the response equals that call's `total_tokens`.
- **BR-10 Token log (D5):** every successful call writes one INFO log record from the logger named `llm_service`, with exactly this message format: `llm_call prompt_tokens=<int> completion_tokens=<int> total_tokens=<int>`. It contains no prompt, reply or credential text. The application MUST configure logging at startup so INFO and WARNING records of this logger appear on the console.
- **BR-11 Empty or odd answer:** if the provider returns no text (`content` is null, empty, missing or not a string), `response` is the empty string and the call still counts as successful (200). If the text is empty and the message has a non-empty `refusal`, or the first choice has `finish_reason` `length`, the call is still 200 and one WARNING record from logger `llm_service` is written with exactly the message `llm_empty_response reason=refusal` or `llm_empty_response reason=length` (refusal wins if both apply). Those records never contain the refusal text, prompt or reply. If the provider `model` is missing or not a string, the response `model` is the model name sent (BR-04).
- **BR-12 Secrets:** keys, endpoint and deployment are never hardcoded, logged, or returned; the dotenv file is never committed or delivered.
- **BR-13 Provider-parameter fallback (N11, N16):** when the provider answers `openai.BadRequestError` whose error `code` is `unsupported_parameter` or `unsupported_value`, the service retries the call once with one adjustment, chosen by the error `param`:
  - `param` is `reasoning_effort`, `temperature` or `top_p`: that parameter is removed from the call.
  - `param` is `max_completion_tokens`: it is removed and `max_tokens` is sent with the same value (only when the error names `max_completion_tokens`; a rejection of `max_tokens` is not adjusted).
  - `param` is `messages[<n>].role` (the role of a message): the role of the persona message changes from `developer` to `system` (the text stays).
  - Rules: an adjustment applies only if it changes the current call (the parameter is present, or the persona role is still `developer`); an adjustment already applied in this call is never applied twice; at most `LLM_MAX_RETRIES` retries per request (setting of BR-14, 3 by default, so 4 attempts in total by default; with 0 the first error is never retried). Any other error, any other `param`, or a non-applicable adjustment is not retried and is mapped by BR-08. If the last attempt still fails, its error is mapped by BR-08 (generic `BadRequestError` gives 502).
  - Cache: each adjustment is remembered for the process (one entry per parameter: `reasoning_effort`, `temperature`, `top_p`, `max_completion_tokens`, `developer_role`) at the moment it is applied, and is applied before the first attempt of every later call. `reset()` clears it.
  - Logging: each time an adjustment is first applied, one WARNING record from logger `llm_service` is written with exactly the message `llm_adjustment parameter=<name>`, where `<name>` is `reasoning_effort`, `temperature`, `top_p`, `max_completion_tokens` or `developer_role`. It never contains prompt, reply or provider text.
  - Client visibility: the API response is not changed and does not tell which parameters were dropped (log only).
- **BR-14 Settings (N17 to N21):** the tunable limits are read from environment variables, after `python-dotenv` has loaded the dotenv file, into one immutable settings object, validated as a whole. They are read and validated when the app starts (import of `main`) and again on every explicit reload (section 8). An invalid value stops startup: importing `main` raises `settings.SettingsError` (a `ValueError`), so `fastapi dev` and any import of the app exit with a non-zero status and the message in stderr. Importing the app never requires credentials (provider variables are not validated at startup, N1). A failed reload leaves the previously active settings unchanged. A variable that is unset, empty or only whitespace takes its default. Values are trimmed of surrounding whitespace.

  | Variable | Default | Rule | Used by |
  |----------|---------|------|---------|
  | `LLM_TIMEOUT_SECONDS` | 60 | finite number greater than 0 (decimals allowed) | BR-07 |
  | `LLM_MAX_COMPLETION_TOKENS_CAP` | 16000 | integer greater than or equal to 1 | validation of `max_completion_tokens` (422 above it) |
  | `LLM_DEFAULT_MAX_COMPLETION_TOKENS` | 2000 | integer greater than or equal to 1 and less than or equal to the cap | BR-03 default |
  | `LLM_DEFAULT_REASONING_EFFORT` | `none` | exactly one of the allowlist of section 4 (lowercase) | BR-03 default |
  | `LLM_MAX_RETRIES` | 3 | integer greater than or equal to 0 | BR-13 retry cap |

  - Integers are decimal digits with an optional sign; `2.5` or `abc` are not integers.
  - Validation order, stopping at the first failure: `LLM_TIMEOUT_SECONDS`, `LLM_MAX_COMPLETION_TOKENS_CAP`, `LLM_DEFAULT_MAX_COMPLETION_TOKENS`, `LLM_DEFAULT_REASONING_EFFORT`, `LLM_MAX_RETRIES`.
  - Exact error messages (the `SettingsError` text; they name the variable and the rule and never contain a value or any credential, endpoint or deployment):
    - `LLM_TIMEOUT_SECONDS must be a number greater than 0`
    - `LLM_MAX_COMPLETION_TOKENS_CAP must be an integer greater than or equal to 1`
    - `LLM_DEFAULT_MAX_COMPLETION_TOKENS must be an integer between 1 and LLM_MAX_COMPLETION_TOKENS_CAP`
    - `LLM_DEFAULT_REASONING_EFFORT must be one of: none, minimal, low, medium, high, xhigh`
    - `LLM_MAX_RETRIES must be an integer greater than or equal to 0`
  - Request validation against the cap: a `max_completion_tokens` below 1 or above the active cap gives 422 (standard FastAPI format). The cap is read when the request is validated, not when the model class is defined, so a reload of the settings changes the boundary.
  - Startup log: each time the settings are loaded, one INFO record from the logger `settings` with exactly the message `settings timeout_seconds=<float> default_max_completion_tokens=<int> max_completion_tokens_cap=<int> default_reasoning_effort=<str> max_retries=<int>` (the timeout always shown as a decimal, for example `60.0`). It contains only these five names and values, never keys, endpoint, deployment or any other variable. The app loads the settings once at startup, after logging is configured (BR-10), so the record appears on the console.
  - Not configurable (fixed in the spec): message and history limits, `temperature` and `top_p` ranges, persona text, and the model name selection (environment only, through `AZURE_OPENAI_DEPLOYMENT` or `OPENAI_MODEL`, BR-04).

### 6.1 Model compatibility

Behaviors that depend on the model configured through the environment variables; the API does not hard-code any of them except where stated:

| Behavior | Depends on the model | How the API copes |
|----------|----------------------|-------------------|
| `reasoning_effort` values | Each family accepts a subset (for example `minimal` in the gpt-5 family, `none` and `xhigh` in newer ones) and some models reject the default `none` | Validation accepts the superset of section 4; the BR-13 fallback drops a value the model rejects; the default effort sent when the request has none is `LLM_DEFAULT_REASONING_EFFORT` (BR-14), so a model that rejects `none` can be served by setting `low` without code change |
| `temperature` and `top_p` | Models may reject them, especially when reasoning is active | Forwarded as sent; BR-13 drops them if rejected |
| `max_completion_tokens` vs `max_tokens` | Recent models use `max_completion_tokens`; some deployments only accept `max_tokens` | `max_completion_tokens` first; BR-13 switches to `max_tokens` if rejected |
| `developer` vs `system` role | Some models or deployments reject `developer` | `developer` first; BR-13 switches to `system` if rejected |
| Reasoning tokens | Reasoning models spend part of `max_completion_tokens` on hidden reasoning and may return empty text | Default cap 16000 and default value 2000, both set with `LLM_MAX_COMPLETION_TOKENS_CAP` and `LLM_DEFAULT_MAX_COMPLETION_TOKENS` (BR-14); empty text is a 200 with a WARNING (BR-11) |
| Answer shape | `usage`, `content`, `refusal`, `finish_reason` and `model` may be missing or null | Tolerant reading (BR-09, BR-11) |
| Latency | High reasoning effort is slow | `LLM_TIMEOUT_SECONDS` (BR-07, BR-14); an invalid value stops startup |
| Number of rejected parameters | A model may reject several parameters one after another | `LLM_MAX_RETRIES` (BR-13, BR-14), 3 by default |

Verified live (2026-12-30) only against `gpt-6-luna`. Other models rely on the fallback and are not verified live.

## 7. Acceptance criteria

Settings in these criteria: unless a criterion says otherwise, the five tunables of BR-14 are unset, so the defaults apply (the conftest of section 8 guarantees it). "Env X=v" means `monkeypatch.setenv` followed by `settings.load()`.

Fake client in these criteria: the fake of section 8, returning by default `content="Hello!"`, `model="gpt-6-luna-test"`, `prompt_tokens=10`, `completion_tokens=5`, `total_tokens=15`. "Sent kwargs" are the keyword arguments the fake received in `chat.completions.create` (for several calls: "call N" is the N-th, counted from 1). "Unsupported error (code, param)" is an `openai.BadRequestError` built with `body={"code": <code>, "param": <param>, "message": "secret-provider-text"}`.

Removed IDs (never reused): AC-31, AC-33, AC-34, AC-81, AC-82 (see section 11).

| ID | Endpoint / Rule | Given | When | Then |
|----|-----------------|-------|------|------|
| AC-01 | POST /chat | default fake | I send `{"message": "Hi"}` | 200 and body is exactly `{"response": "Hello!", "tokens_used": 15, "model": "gpt-6-luna-test"}` |
| AC-02 | POST /chat · BR-01 | default fake | I send `{"message": "Second", "history": [{"role": "user", "content": "First"}, {"role": "assistant", "content": "Answer"}]}` | the sent `messages` have 4 items: roles `developer`, `user`, `assistant`, `user`; the contents of items 2 to 4 are `First`, `Answer`, `Second` |
| AC-03 | POST /chat · BR-02 | default fake | I send `{"message": "Hi"}` | the first sent message is `{"role": "developer", "content": "You are a helpful assistant. Answer clearly and concisely, in the same language as the user's last message."}` and with no `history` there are exactly 2 messages |
| AC-04 | POST /chat · BR-03 | default fake | I send `{"message": "Hi"}` | sent kwargs include `max_completion_tokens=2000` and `reasoning_effort="none"`, and do not include `temperature`, `top_p`, `max_tokens` or `stream` |
| AC-05 | POST /chat · BR-03 | default fake | I send `{"message": "Hi", "temperature": 0.7, "top_p": 0.9, "max_completion_tokens": 300}` | 200 and sent kwargs include `temperature=0.7`, `top_p=0.9`, `max_completion_tokens=300`, `reasoning_effort="none"` |
| AC-06 | POST /chat · BR-03 | default fake | I send `{"message": "Hi", "reasoning_effort": "low"}` | 200 and sent kwargs include `reasoning_effort="low"` and do not include `temperature` or `top_p` |
| AC-07 | POST /chat · BR-04 | env with Azure deployment `gpt-6-luna` | I send `{"message": "Hi"}` | sent kwargs include `model="gpt-6-luna"` |
| AC-08 | POST /chat · validation | — | I send `{}` | 422 |
| AC-09 | POST /chat · validation | — | I send `{"message": ""}` | 422 |
| AC-10 | POST /chat · validation | — | I send `{"message": "   "}` | 422 |
| AC-11 | POST /chat · validation | — | I send a `message` of 2001 characters | 422 |
| AC-12 | POST /chat · validation | default fake | I send a `message` of exactly 2000 characters | 200 |
| AC-13 | POST /chat · validation | — | I send `{"message": 123}` | 422 |
| AC-14 | POST /chat · validation | — | I send `{"message": "Hi", "model": "gpt-4o"}` | 422 and the fake is not called |
| AC-15 | POST /chat · validation | — | I send `{"message": "Hi", "max_tokens": 100}` | 422 |
| AC-16 | POST /chat · validation | default fake | I send `history` with exactly 20 valid items | 200 |
| AC-17 | POST /chat · validation | — | I send `history` with 21 valid items | 422 |
| AC-18 | POST /chat · validation · D3 | — | I send `history` with an item `{"role": "system", "content": "x"}` | 422 and the fake is not called |
| AC-19 | POST /chat · validation · D3 | — | I send `history` with an item `{"role": "developer", "content": "x"}` | 422 |
| AC-20 | POST /chat · validation | — | I send `history` with an item `{"role": "user", "content": ""}` | 422 |
| AC-21 | POST /chat · validation | — | I send `history` with an item whose `content` has 2001 characters | 422 |
| AC-22 | POST /chat · validation | — | I send `history` with an item `{"role": "user"}` (no `content`) | 422 |
| AC-23 | POST /chat · validation | — | I send `history` with an item `{"role": "user", "content": "x", "extra": 1}` | 422 |
| AC-24 | POST /chat · validation | — | I send `{"message": "Hi", "temperature": 2.1}` | 422 |
| AC-25 | POST /chat · validation | — | I send `{"message": "Hi", "temperature": -0.1}` | 422 |
| AC-26 | POST /chat · validation | — | I send `{"message": "Hi", "top_p": 1.1}` | 422 |
| AC-27 | POST /chat · validation | — | I send `{"message": "Hi", "top_p": -0.1}` | 422 |
| AC-28 | POST /chat · validation (changed in 1.1: cap 4000 to 16000; in 1.2: default settings, cap from BR-14) | default settings | I send `{"message": "Hi", "max_completion_tokens": 16001}` | 422 |
| AC-29 | POST /chat · validation | — | I send `{"message": "Hi", "max_completion_tokens": 0}` | 422 |
| AC-30 | POST /chat · validation (changed in 1.1: cap 4000 to 16000; in 1.2: default settings, cap from BR-14) | default settings, default fake | I send `{"message": "Hi", "max_completion_tokens": 16000}` | 200 and sent kwargs include `max_completion_tokens=16000` |
| AC-32 | POST /chat · validation | default fake | I send `{"message": "Hi", "reasoning_effort": "xhigh"}` | 200 and sent kwargs include `reasoning_effort="xhigh"` |
| AC-35 | POST /chat · N4 | default fake | I send `{"message": "Hi", "temperature": 0.5, "reasoning_effort": null}` | 200 and sent kwargs include `temperature=0.5`, `reasoning_effort="none"` |
| AC-36 | GET /chat/stats | no call made since reset | I request `GET /chat/stats` | 200 and body is `{"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}` |
| AC-37 | GET /chat/stats · BR-09 | one successful call with usage 10/5/15 | I request `GET /chat/stats` | 200 and body is `{"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}` |
| AC-38 | GET /chat/stats · BR-09 | two successful calls with usage 10/5/15 and 20/8/28 | I request `GET /chat/stats` | 200 and body is `{"prompt_tokens": 30, "completion_tokens": 13, "total_tokens": 43}` |
| AC-39 | POST /chat · BR-09 | a call with usage 20/8/28 | I send `{"message": "Hi"}` | `tokens_used` is 28 |
| AC-40 | GET /chat/stats · BR-09 | one provider failure (timeout) and one 422 request | I request `GET /chat/stats` | body has all three values 0 |
| AC-41 | POST /chat · BR-10 | default fake, log capture at INFO | I send `{"message": "secret-prompt-text"}` | one record from logger `llm_service` with message `llm_call prompt_tokens=10 completion_tokens=5 total_tokens=15`, and no captured record contains `secret-prompt-text` or `Hello!` |
| AC-42 | POST /chat · BR-11 | fake returning `content=None` | I send `{"message": "Hi"}` | 200 and `response` is `""` |
| AC-43 | POST /chat · BR-08 | fake raising `openai.APITimeoutError` | I send `{"message": "Hi"}` | 504 and body `{"detail": "The language model request timed out"}` |
| AC-44 | POST /chat · BR-08 | fake raising `openai.RateLimitError` | I send `{"message": "Hi"}` | 429 and body `{"detail": "The language model is rate limited, try again later"}` |
| AC-45 | POST /chat · BR-08 | fake raising `openai.BadRequestError` with error code `content_filter` | I send `{"message": "Hi"}` | 400 and body `{"detail": "The request was rejected by the content filter"}` |
| AC-46 | POST /chat · BR-08 | fake returning `finish_reason="content_filter"` | I send `{"message": "Hi"}` | 400 and body `{"detail": "The request was rejected by the content filter"}`, and stats stay at 0 |
| AC-47 | POST /chat · BR-08 | fake raising `openai.APIConnectionError` | I send `{"message": "Hi"}` | 502 and body `{"detail": "The language model request failed"}` |
| AC-48 | POST /chat · BR-08 (changed in 1.1: code made explicit) | fake raising `openai.BadRequestError` with error code `invalid_prompt` (not `content_filter`, `unsupported_parameter` or `unsupported_value`) | I send `{"message": "Hi"}` | 502 and body `{"detail": "The language model request failed"}`, and the fake was called once |
| AC-49 | POST /chat · BR-08 | fake raising `openai.InternalServerError` | I send `{"message": "Hi"}` | 502 and body `{"detail": "The language model request failed"}` |
| AC-50 | POST /chat · BR-08, BR-12 | fake raising `openai.AuthenticationError` whose message contains `https://secret.example/key-123` | I send `{"message": "Hi"}` | 502 and the response text contains neither `secret.example` nor `key-123` |
| AC-51 | POST /chat · BR-05 | no client configured, Azure and OpenAI variables unset | I send `{"message": "Hi"}` | 503 and body `{"detail": "The language model is not configured"}` |
| AC-52 | POST /chat · BR-05, BR-06 | no client configured, `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_DEPLOYMENT` set, `OpenAI` class replaced by a recording fake | I send `{"message": "Hi"}` | the class is constructed with `base_url` equal to the endpoint and `api_key` equal to the Azure key, and sent `model` is the deployment |
| AC-53 | POST /chat · BR-05, BR-06 | no client configured, Azure endpoint unset, `OPENAI_API_KEY` and `OPENAI_MODEL` set, `OpenAI` replaced by a recording fake | I send `{"message": "Hi"}` | the class is constructed with `api_key` equal to the OpenAI key and without `base_url`, and sent `model` is `OPENAI_MODEL` |
| AC-54 | POST /chat · BR-05 | no client configured, Azure endpoint and OpenAI key both set, `OpenAI` replaced by a recording fake | I send `{"message": "Hi"}` | the class is constructed with the Azure `base_url` (Azure wins) |
| AC-55 | POST /chat · BR-07 (changed in 1.1: variable unset made explicit; in 1.2: default from settings) | no client configured, a provider set, `LLM_TIMEOUT_SECONDS` unset (default settings), `OpenAI` replaced by a recording fake | I send `{"message": "Hi"}` | the class is constructed with `timeout=60` |
| AC-56 | POST /chat · validation · N9 | default fake | I send `{"message": "Hi", "reasoning_effort": "minimal"}` | 200 and sent kwargs include `reasoning_effort="minimal"` |
| AC-57 | POST /chat · validation | — | I send `{"message": "Hi", "reasoning_effort": "extreme"}` | 422 and the fake is not called |
| AC-58 | POST /chat · BR-03, N10 | default fake | I send `{"message": "Hi", "temperature": 0.5, "reasoning_effort": "medium"}` | 200 and sent kwargs include `temperature=0.5` and `reasoning_effort="medium"` |
| AC-59 | POST /chat · BR-03, N10 | default fake | I send `{"message": "Hi", "top_p": 0.5, "reasoning_effort": "high"}` | 200 and sent kwargs include `top_p=0.5` and `reasoning_effort="high"` |
| AC-60 | POST /chat · BR-13 | fake whose call 1 raises Unsupported error (`unsupported_value`, `reasoning_effort`), then default response | I send `{"message": "Hi"}` | 200 and body as AC-01; the fake was called twice; call 2 has no `reasoning_effort` and still has `max_completion_tokens=2000` and the same `messages` |
| AC-61 | POST /chat · BR-13 | fake whose call 1 raises Unsupported error (`unsupported_parameter`, `temperature`), then default response | I send `{"message": "Hi", "temperature": 0.7}` | 200; the fake was called twice; call 2 has no `temperature` and has `reasoning_effort="none"` |
| AC-62 | POST /chat · BR-13 | fake whose call 1 raises Unsupported error (`unsupported_parameter`, `top_p`), then default response | I send `{"message": "Hi", "top_p": 0.9}` | 200; the fake was called twice; call 2 has no `top_p` |
| AC-63 | POST /chat · BR-13 | fake whose call 1 raises Unsupported error (`unsupported_parameter`, `max_completion_tokens`), then default response | I send `{"message": "Hi", "max_completion_tokens": 300}` | 200; the fake was called twice; call 2 has `max_tokens=300` and has no `max_completion_tokens` |
| AC-64 | POST /chat · BR-13 | fake whose call 1 raises Unsupported error (`unsupported_value`, `messages[0].role`), then default response | I send `{"message": "Hi"}` | 200; the fake was called twice; in call 2 the first message is `{"role": "system", "content": <the persona text of BR-02>}` and the other messages are unchanged |
| AC-65 | POST /chat · BR-13 retry cap (changed in 1.2: default `LLM_MAX_RETRIES`=3 made explicit) | default settings, fake whose calls 1 to 4 raise Unsupported errors for `reasoning_effort`, `temperature`, `top_p`, `max_completion_tokens` in that order | I send `{"message": "Hi", "temperature": 0.7, "top_p": 0.9}` | 502 and body `{"detail": "The language model request failed"}`; the fake was called exactly 4 times |
| AC-66 | POST /chat · BR-13 no repeat | fake whose calls 1 and 2 both raise Unsupported error (`unsupported_value`, `reasoning_effort`) | I send `{"message": "Hi"}` | 502 and body `{"detail": "The language model request failed"}`; the fake was called exactly 2 times |
| AC-67 | POST /chat · BR-13 cache | fake whose call 1 raises Unsupported error (`unsupported_value`, `reasoning_effort`), then default responses | I send `{"message": "Hi"}` and then `{"message": "Again"}` | both 200; the fake was called 3 times in total; call 3 (first attempt of the second request) has no `reasoning_effort` |
| AC-68 | POST /chat · BR-13 reset | the scenario of AC-67 done, then `llm_service.reset()` and `configure(fake)` again | I send `{"message": "Hi"}` | the first attempt after the reset includes `reasoning_effort="none"` (the cache was cleared) |
| AC-69 | POST /chat · BR-13 logging | log capture at WARNING, fake whose call 1 raises Unsupported error (`unsupported_value`, `reasoning_effort`) with message `secret-provider-text`, then default response | I send `{"message": "secret-prompt-text"}` | exactly one WARNING record from logger `llm_service` with message `llm_adjustment parameter=reasoning_effort`; no captured record contains `secret-prompt-text`, `secret-provider-text` or `Hello!`; the response body has only the keys `response`, `tokens_used`, `model` |
| AC-70 | POST /chat · BR-13 | fake raising Unsupported error (`unsupported_parameter`, `stop`) | I send `{"message": "Hi"}` | 502 and body `{"detail": "The language model request failed"}`; the fake was called once |
| AC-71 | POST /chat · BR-13 | fake raising Unsupported error (`unsupported_parameter`, `temperature`) | I send `{"message": "Hi"}` (no `temperature` sent) | 502 and body `{"detail": "The language model request failed"}`; the fake was called once |
| AC-72 | POST /chat · BR-13, BR-08 | fake whose call 1 raises Unsupported error (`unsupported_value`, `reasoning_effort`) and call 2 raises `BadRequestError` with code `content_filter` | I send `{"message": "Hi"}` | 400 and body `{"detail": "The request was rejected by the content filter"}`; the fake was called twice |
| AC-73 | POST /chat · BR-13, BR-09, BR-10 | log capture at INFO, fake whose call 1 raises Unsupported error (`unsupported_value`, `reasoning_effort`), then default response (usage 10/5/15) | I send `{"message": "Hi"}` then request `GET /chat/stats` | stats are `{"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}` and exactly one `llm_call` record exists |
| AC-74 | POST /chat · BR-09 | fake returning `usage=None` | I send `{"message": "Hi"}` | 200, `tokens_used` is 0, `GET /chat/stats` is all 0, and the log record is `llm_call prompt_tokens=0 completion_tokens=0 total_tokens=0` |
| AC-75 | POST /chat · BR-09 | fake returning an answer object with no `usage` attribute | I send `{"message": "Hi"}` | 200 and `tokens_used` is 0 |
| AC-76 | POST /chat · BR-11 | fake returning `content=["not", "text"]` (not a string) | I send `{"message": "Hi"}` | 200 and `response` is `""` |
| AC-77 | POST /chat · BR-11 | log capture at WARNING, fake returning `content=None`, `refusal="secret-refusal-text"`, `finish_reason="stop"` | I send `{"message": "Hi"}` | 200, `response` is `""`, one WARNING record `llm_empty_response reason=refusal`, and no captured record contains `secret-refusal-text` |
| AC-78 | POST /chat · BR-11 | log capture at WARNING, fake returning `content=""`, `finish_reason="length"`, usage 10/5/15 | I send `{"message": "Hi"}` | 200, `response` is `""`, one WARNING record `llm_empty_response reason=length`, and `GET /chat/stats` counts 10/5/15 |
| AC-79 | POST /chat · BR-11 (assumption) | fake returning `model=None` | I send `{"message": "Hi"}` | 200 and `model` in the body is `gpt-6-luna` (the model name sent) |
| AC-80 | POST /chat · BR-07 (changed in 1.2: set through settings) | no client configured, a provider set, env `LLM_TIMEOUT_SECONDS=120`, `OpenAI` replaced by a recording fake | I send `{"message": "Hi"}` | the class is constructed with `timeout=120` |
| AC-83 | Settings · BR-14 (assumption) | env `LLM_TIMEOUT_SECONDS=abc` | `settings.load()` is called | it raises `SettingsError` with text `LLM_TIMEOUT_SECONDS must be a number greater than 0` |
| AC-84 | Settings · BR-14 (assumption) | env `LLM_TIMEOUT_SECONDS=0` | `settings.load()` is called | it raises `SettingsError` with text `LLM_TIMEOUT_SECONDS must be a number greater than 0` |
| AC-85 | Settings · BR-14 (assumption) | env `LLM_TIMEOUT_SECONDS=-5` | `settings.load()` is called | it raises `SettingsError` with text `LLM_TIMEOUT_SECONDS must be a number greater than 0` |
| AC-86 | Settings · BR-14 (assumption) | env `LLM_DEFAULT_MAX_COMPLETION_TOKENS=16001`, cap unset (16000) | `settings.load()` is called | it raises `SettingsError` with text `LLM_DEFAULT_MAX_COMPLETION_TOKENS must be an integer between 1 and LLM_MAX_COMPLETION_TOKENS_CAP` |
| AC-87 | Settings · BR-14 (assumption) | env `LLM_DEFAULT_MAX_COMPLETION_TOKENS=0` | `settings.load()` is called | it raises `SettingsError` with text `LLM_DEFAULT_MAX_COMPLETION_TOKENS must be an integer between 1 and LLM_MAX_COMPLETION_TOKENS_CAP` |
| AC-88 | Settings · BR-14 (assumption) | env `LLM_MAX_COMPLETION_TOKENS_CAP=0` | `settings.load()` is called | it raises `SettingsError` with text `LLM_MAX_COMPLETION_TOKENS_CAP must be an integer greater than or equal to 1` |
| AC-89 | Settings · BR-14 (assumption) | env `LLM_DEFAULT_REASONING_EFFORT=extreme` | `settings.load()` is called | it raises `SettingsError` with text `LLM_DEFAULT_REASONING_EFFORT must be one of: none, minimal, low, medium, high, xhigh` |
| AC-90 | Settings · BR-14 (assumption) | env `LLM_MAX_RETRIES=-1` | `settings.load()` is called | it raises `SettingsError` with text `LLM_MAX_RETRIES must be an integer greater than or equal to 0` |
| AC-91 | Settings · BR-14 (assumption) | env `LLM_MAX_RETRIES=1.5` | `settings.load()` is called | it raises `SettingsError` with text `LLM_MAX_RETRIES must be an integer greater than or equal to 0` |
| AC-92 | Startup · BR-14 (assumption) | a new Python process started from the project root with `LLM_TIMEOUT_SECONDS=abc` in its environment and no provider variables | the process runs `import main` | it exits with a non-zero status and its stderr contains `LLM_TIMEOUT_SECONDS must be a number greater than 0` |
| AC-93 | Settings · BR-14 | the five tunables unset | `settings.load()` is called | the result has `timeout_seconds=60`, `default_max_completion_tokens=2000`, `max_completion_tokens_cap=16000`, `default_reasoning_effort="none"`, `max_retries=3` |
| AC-94 | Settings · BR-14 | the five tunables set to the empty string | `settings.load()` is called | the result has the same five default values as AC-93 |
| AC-95 | POST /chat · BR-14 | env `LLM_MAX_COMPLETION_TOKENS_CAP=500`, `LLM_DEFAULT_MAX_COMPLETION_TOKENS=100`, default fake | I send `{"message": "Hi", "max_completion_tokens": 501}` | 422 and the fake is not called |
| AC-96 | POST /chat · BR-14 | env `LLM_MAX_COMPLETION_TOKENS_CAP=500`, `LLM_DEFAULT_MAX_COMPLETION_TOKENS=100`, default fake | I send `{"message": "Hi", "max_completion_tokens": 500}` | 200 and sent kwargs include `max_completion_tokens=500` |
| AC-97 | POST /chat · BR-03, BR-14 | env `LLM_DEFAULT_MAX_COMPLETION_TOKENS=800`, default fake | I send `{"message": "Hi"}` | sent kwargs include `max_completion_tokens=800` |
| AC-98 | POST /chat · BR-03, BR-14 | env `LLM_DEFAULT_REASONING_EFFORT=low`, default fake | I send `{"message": "Hi"}` | sent kwargs include `reasoning_effort="low"` |
| AC-99 | POST /chat · BR-13, BR-14 | env `LLM_MAX_RETRIES=1`, fake whose calls 1 and 2 raise Unsupported errors for `reasoning_effort` and `temperature` | I send `{"message": "Hi", "temperature": 0.7}` | 502 and body `{"detail": "The language model request failed"}`; the fake was called exactly 2 times |
| AC-100 | POST /chat · BR-13, BR-14 | env `LLM_MAX_RETRIES=0`, fake whose call 1 raises Unsupported error (`unsupported_value`, `reasoning_effort`), then default response | I send `{"message": "Hi"}` | 502 and body `{"detail": "The language model request failed"}`; the fake was called exactly once |
| AC-101 | Settings · BR-14 | log capture at INFO, default settings, Azure variables of the conftest set (endpoint, key `test-key`, deployment `gpt-6-luna`) | `settings.load()` is called | exactly one record from logger `settings` with message `settings timeout_seconds=60.0 default_max_completion_tokens=2000 max_completion_tokens_cap=16000 default_reasoning_effort=none max_retries=3`, and no captured record contains `test-key`, `example.openai.azure.com` or `gpt-6-luna` |
| AC-102 | Settings · BR-14 | the active settings are the defaults, env `LLM_TIMEOUT_SECONDS=abc` is then set and `settings.load()` raised `SettingsError` (AC-83), default fake | I send `{"message": "Hi"}` | 200 and sent kwargs include `max_completion_tokens=2000` (the failed reload left the previous settings active) |

## 8. Test contract

- The app is imported as `from main import app` and used with `fastapi.testclient.TestClient(app)`.
- `llm_service` exposes two functions for tests (they are part of the contract):
  - `configure(client)`: makes the module use `client` instead of building one from the environment (BR-06 lazy creation is skipped).
  - `reset()`: removes any configured or cached client, sets the stats counter to zero and clears the BR-13 adjustment cache.
- `settings` exposes (part of the contract): `load()`, which reads the five tunables of BR-14 from the process environment, validates them, makes them the active settings used by `schemas.py` (cap check at validation time), `llm_service.py` (defaults, timeout, retry cap) and the startup log, logs the BR-14 INFO record and returns the settings object (attributes `timeout_seconds`, `default_max_completion_tokens`, `max_completion_tokens_cap`, `default_reasoning_effort`, `max_retries`); and `SettingsError`, the `ValueError` subclass raised on an invalid value. `load()` does not read the dotenv file; `main.py` calls `load_dotenv()` before the first `settings.load()`. The Pydantic limit is owned by `schemas.py` (a validator on `max_completion_tokens` comparing with the active cap), the values and their validation by `settings.py`.
- `tests/conftest.py` (tester) MUST: before importing `main`, set the five tunables to the empty string in `os.environ`, so a developer's dotenv file (never overriding variables already set) cannot affect the import; and, for every test: call `llm_service.reset()` before and after; set with `monkeypatch` the variables `AZURE_OPENAI_ENDPOINT=https://example.openai.azure.com/openai/v1`, `AZURE_OPENAI_API_KEY=test-key`, `AZURE_OPENAI_DEPLOYMENT=gpt-6-luna`, and delete `OPENAI_API_KEY`, `OPENAI_MODEL` and the five tunables; call `settings.load()` after that (defaults active) and again after `monkeypatch` is undone at teardown; and call `llm_service.configure(fake)` (except in AC-51 to AC-55 and AC-80, which call `reset()` and set the environment explicitly). A test that needs other values sets them with `monkeypatch.setenv` and calls `settings.load()` itself, before `reset()` and `configure()` when the timeout is involved (the timeout is read when the client is created).
- The settings error tests (AC-83 to AC-91) use `pytest.raises(settings.SettingsError)` and compare `str(exc.value)` with the exact text. AC-92 runs a subprocess with the interpreter of the test run (`sys.executable`), the project root as working directory and an explicit environment.
- The fake client is an object with `chat.completions.create(**kwargs)` that:
  - records a copy of the kwargs of each call (the list of calls, in order; copies, so later changes to the `messages` list do not alter earlier records);
  - takes an optional ordered list of outcomes; each call consumes the next outcome, which is either a response object or an exception to raise; when the list is empty it returns the default response. This lets a test make only the first N calls fail, or fail with a different error on each call;
  - builds responses with `.model`, `.choices[0].message.content`, `.choices[0].message.refusal` (default `None`), `.choices[0].finish_reason` (default `"stop"`) and `.usage.prompt_tokens`, `.usage.completion_tokens`, `.usage.total_tokens`; each of these is settable, including `usage=None`, an answer object with no `usage` attribute, `content` of any type and `model=None`.
- Provider errors are built with the real `openai` classes. `BadRequestError` is built as `openai.BadRequestError(message, response=httpx.Response(400, request=httpx.Request("POST", "https://example.invalid")), body={"code": <code>, "param": <param>, "message": <text>})`, so that the error exposes `code` and `param`. The service reads `code` and `param` from the exception attributes and never from the message text.
- For AC-52 to AC-55 and AC-80 the tester replaces the name `OpenAI` inside `llm_service` (it MUST be imported as `from openai import OpenAI` so `monkeypatch.setattr(llm_service, "OpenAI", ...)` works) with a class that records its constructor kwargs and returns the fake.
- Log assertions use pytest `caplog` filtered to the logger `llm_service` (or `settings` for AC-101).
- No test calls the real provider; tests do not read a dotenv file.

## 9. Open questions and assumptions

Assumptions from `docs/client_request.md` (copied) and new ones found by the architect. ACs that depend on an assumption are marked `(assumption)` here.

| ID | Question / decision | Assumption adopted | Risk | ACs |
|----|---------------------|--------------------|------|-----|
| D1 | How is the provider chosen? | Azure when `AZURE_OPENAI_ENDPOINT` is set, else OpenAI with `OPENAI_API_KEY` and `OPENAI_MODEL` (names assumed) | A stale Azure endpoint silently wins over OpenAI keys | AC-51 to AC-54 (assumption) |
| D2 | Model and parameters | `gpt-6-luna` by default; send `max_completion_tokens` and `reasoning_effort`; `temperature`/`top_p` only when the client sends them. Verified live on 2026-12-30 only for `gpt-6-luna`. Amended in 1.1: the rule "422 when `temperature`/`top_p` is sent with an effort other than `none`" is dropped (see N10) | A model that rejects a parameter relies on the BR-13 fallback | AC-04 to AC-06, AC-24 to AC-30, AC-32, AC-35, AC-56 to AC-59 (assumption) |
| D3 | Role of the assistant definition | `developer` role; `history` only `user`/`assistant`. Switching to `system` is possible at no technical cost, and BR-13 does it automatically if the provider rejects `developer` | Rubric reader looks for `system`; README must explain | AC-02, AC-03, AC-18, AC-19, AC-64 (assumption) |
| D4 | Shape of `history` items | `{"role": "user"\|"assistant", "content": str}` | A different shape from a grader gives 422 | AC-02, AC-16 to AC-23 (assumption) |
| D5 | What is `tokens_used` | Integer, the call's `total_tokens`; breakdown in stats and per-call log | A grader expecting an object gets a number | AC-01, AC-37 to AC-41 (assumption) |
| A1 | Input and output limits | `message` 1-2000, `history` max 20 items of 1-2000, `temperature` 0-2, `top_p` 0-1, `max_completion_tokens` default 2000 cap 16000 (cap raised from 4000 in 1.1, see N12; configurable in 1.2, see N17), `reasoning_effort` allowlist (N9) and default `none` | Cap too low: reasoning model returns an empty or truncated answer; too high: cost | AC-09 to AC-17, AC-20 to AC-30, AC-32, AC-56, AC-57 (assumption) |
| A2 | Provider failures | Timeout 504, rate limit 429, content filter 400, other 502; fixed generic bodies; failed calls do not change stats | A grader may expect other codes | AC-43 to AC-50 (assumption) |
| A3 | Persona text and language | The fixed text of BR-02; the model answers in the user's language | One persona for three different scenarios | AC-03 (assumption) |
| A4 | Meaning of "session" | Process-wide in-memory counter, reset on restart, updated only on success; `completion_tokens` as returned (includes reasoning tokens); concurrent requests could race | Lost on restart, shared by all callers, cost looks higher than visible text | AC-36 to AC-40 (assumption) |
| A5 | Azure client class | Plain `OpenAI` with `base_url` from `AZURE_OPENAI_ENDPOINT` (Azure v1 URL); `AZURE_OPENAI_API_VERSION` unused | Rubric looks for `AzureOpenAI`; a non-v1 endpoint needs `AzureOpenAI` | AC-52 (assumption) |
| N1 | (new) Behavior when no provider is configured | 503 with fixed body, instead of failing at startup | A grader may expect a startup failure | AC-51 (assumption) |
| N2 | (new, amended in 1.1 and 1.2) Timeout value and configurability | Default 60 seconds, overridable with `LLM_TIMEOUT_SECONDS`, read from the settings (see N13) | Slow reasoning calls with `xhigh` may still time out if the variable is not raised | AC-55, AC-43, AC-80, AC-83 to AC-85 (assumption) |
| N3 | (new) Whitespace-only `message` or `content` | Rejected with 422 | A grader may send a blank message and expect 200 | AC-10 (assumption) |
| N4 | (new) Explicit `null` for optional fields | Treated as "not sent" | A strict grader may expect 422 | AC-35 (assumption) |
| N5 | (new, amended in 1.1) Empty provider text | 200 with `response` `""`; a refusal or a `length` finish with empty text also gives 200 plus a WARNING without text | A truncated reasoning answer looks like success | AC-42, AC-76 to AC-78 (assumption) |
| N6 | (new) `GET /chat/stats` body | Only the three token sums, no call count | A grader may expect extra fields | AC-36 to AC-38 (assumption) |
| N7 | (new) Content-filter finish with successful HTTP | Treated as 400 and not counted in stats | Tokens were billed but are not counted | AC-46 (assumption) |
| N8 | (new) `model` in the response | The `model` value returned by the provider, not the configured deployment name | Differs from the deployment name | AC-01 (assumption) |
| N9 | (new in 1.1) `reasoning_effort` allowlist | `none`, `minimal`, `low`, `medium`, `high`, `xhigh`; the provider decides if the model accepts the value | A future effort level is rejected with 422 until the spec adds it; a value the model does not accept is dropped by BR-13 and the client is not told | AC-56, AC-57 (assumption) |
| N10 | (new in 1.1) `temperature`/`top_p` with a reasoning effort | Validation accepts any combination and forwards it; the provider decides (replaces the 422 rule of D2) | A model that rejects them silently runs without them (log only) | AC-58, AC-59 (assumption) |
| N11 | (new in 1.1) Provider-parameter fallback and client visibility | BR-13: up to 3 retries, one adjustment each, per-process cache, one WARNING per adjustment, response unchanged | A client that sets `temperature` cannot tell it was ignored; the cache can keep an adjustment after a one-off error | AC-60 to AC-73 (assumption) |
| N12 | (new in 1.1, amended in 1.2) `max_completion_tokens` cap | Default cap 16000 and default value 2000; both are now settings (`LLM_MAX_COMPLETION_TOKENS_CAP`, `LLM_DEFAULT_MAX_COMPLETION_TOKENS`, N17) | Higher cap means a higher possible cost per call | AC-28, AC-30, AC-86 to AC-88, AC-95 to AC-97 (assumption) |
| N13 | (new in 1.1, replaced in 1.2) Timeout configuration | `LLM_TIMEOUT_SECONDS`, default 60. In 1.1 an invalid value silently fell back to 60; in 1.2 (human decision) an invalid value stops startup with a clear message (BR-14, N18) | A typo makes the app refuse to start (intended) | AC-80, AC-83 to AC-85, AC-92 (assumption) |
| N14 | (new in 1.1) Tolerant reading of the answer | Missing or null `usage` counts as 0/0/0; non-string `content` gives `""`; missing `model` gives the model sent | Stats under-count tokens that were billed | AC-74 to AC-79 (assumption) |
| N15 | (new in 1.1) Supported models | gpt-5 family, `gpt-6-luna` and similar recent OpenAI chat models; `gpt-4` and older are out of scope; only `gpt-6-luna` verified live | Other models behave as documented only if the provider sends the expected error `code` and `param` | AC-60 to AC-73 (assumption) |
| N16 | (new in 1.1) Detection of unsupported parameters | Only through `BadRequestError.code` (`unsupported_parameter`, `unsupported_value`) and `.param`; never through message text | Azure deployments may use other codes or an empty `param`; then the call fails with 502 instead of being adjusted | AC-60 to AC-72 (assumption) |

| N17 | (new in 1.2) Tunable limits as settings | Five optional variables in the dotenv file, one `settings` module, defaults when unset or empty (BR-14); mechanism is `python-dotenv` plus `os.environ`, no new file format or dependency | An operator can set a high cap and raise cost; defaults are safe | AC-93 to AC-98 (assumption) |
| N18 | (new in 1.2) Failure mode of invalid settings | Fail loudly at startup (human decision); one exact message per variable, first failure only, naming variable and rule but not the value | Only one problem is reported per start | AC-83 to AC-92 (assumption) |
| N19 | (new in 1.2) Settings are validated together | The default must not exceed the cap; with a custom cap below 2000 the default must be set too, or startup fails | A lowered cap alone stops startup (intended, forces a consistent pair) | AC-86, AC-95, AC-96 (assumption) |
| N20 | (new in 1.2) Settings reload and test control | `settings.load()` re-reads `os.environ`, replaces the active settings and is the only mechanism tests use; a failed load keeps the previous settings; the Pydantic cap check reads the active cap at validation time | Settings are process-global state; tests must reload after changing env | AC-93 to AC-102 (assumption) |
| N21 | (new in 1.2) Startup log of settings | One INFO record per `load()` from logger `settings`, five names and values only | Values of tunables (not secrets) appear in logs | AC-101 (assumption) |
| N22 | (new in 1.2) `LLM_MAX_RETRIES` scope | Caps only the BR-13 adjustment retries; adjustments from the cache before the first attempt do not count; no retry on timeout, rate limit or 5xx | A value above 5 cannot be used because only five adjustments exist (the "never twice" rule stops earlier) | AC-65, AC-99, AC-100 (assumption) |

Left for later by the client: HTML view with Jinja2, Flask variant (optional, not graded).

## 10. Non-functional requirements (client rubric, no AC)

Mapping of the five graded criteria of `docs/client_request.md`:

| Criterion | Where covered |
|-----------|---------------|
| 1. Credentials in dotenv and LLM client | NFR-01 to NFR-03, BR-05, BR-06, BR-12, BR-14, AC-52 to AC-55, AC-80, AC-83 to AC-102 |
| 2. Working `POST /chat` | AC-01 to AC-35, AC-56 to AC-79, AC-95 to AC-100 |
| 3. `GET /chat/stats` with tokens | AC-36 to AC-41, AC-73 to AC-75 |
| 4. Three scenarios in the README | NFR-07 (human) |
| 5. Cost estimate and two optimizations | NFR-07 (human) |

- **NFR-01 Structure:** files `main.py` (startup, dotenv loading, logging setup, first `settings.load()`, router registration), `router_chat.py` (`POST /chat`, `GET /chat/stats`), `llm_service.py` (client, call, fallback, counter, `configure`, `reset`), `schemas.py` (Pydantic models), `settings.py` (tunable limits: `load()`, `SettingsError`; new in 1.2), `.env.example`, `requirements.txt`, `requirements-dev.txt`, `README.md`.
- **NFR-02 Dotenv:** `python-dotenv` loads the dotenv file when the app starts; the real file is git-ignored and never delivered.
- **NFR-03 `.env.example`:** lists these names, secrets and provider settings with empty values and no real secrets, the five tunables with their defaults as values (the human creates or updates the file; the architect cannot write it). The model is chosen only by `AZURE_OPENAI_DEPLOYMENT` or `OPENAI_MODEL`. Intended content:

  ```text
  # Azure AI Foundry / Azure OpenAI (used when AZURE_OPENAI_ENDPOINT is set)
  AZURE_OPENAI_API_KEY=
  AZURE_OPENAI_ENDPOINT=
  AZURE_OPENAI_DEPLOYMENT=
  AZURE_OPENAI_API_VERSION=

  # Direct OpenAI (used when the Azure endpoint is empty)
  OPENAI_API_KEY=
  OPENAI_MODEL=

  # Tunable limits (optional; an unset or empty value takes the default; an invalid value stops startup)
  LLM_TIMEOUT_SECONDS=60
  LLM_DEFAULT_MAX_COMPLETION_TOKENS=2000
  LLM_MAX_COMPLETION_TOKENS_CAP=16000
  LLM_DEFAULT_REASONING_EFFORT=none
  LLM_MAX_RETRIES=3
  ```
- **NFR-04 Startup:** `.venv/bin/python -m fastapi dev main.py` starts the app without credentials; `/docs` lists the two endpoints.
- **NFR-05 Code style:** `AGENTS.md` development rules (bare code; refactor adds typing and docs later).
- **NFR-06 Quality gates:** pytest green, mypy clean on `main.py router_chat.py llm_service.py schemas.py settings.py` (the AGENTS.md command lists four files; adding `settings.py` is a proposed human change), ruff clean.
- **NFR-07 README (human, needs live credentials):** install and run steps; provider and model; English request examples including `history`; the three scenarios (technical, creative, practical advice) with prompt, `temperature`/`top_p`/`max_completion_tokens`/`reasoning_effort`, response, capture and effect of the parameters; token table per call built from the BR-10 log; cost estimate from the provider calculator; at least two optimizations; one sentence on `developer` instead of `system` (D3), `max_completion_tokens` instead of `max_tokens` (D2), plain `OpenAI` client for Azure (A5), and how to switch model through the environment variables with the fallback of BR-13 (section 6.1); the five tunables of BR-14 and the fail-at-startup behavior.

## 11. Change history

| Version | Date | Change | Affected ACs |
|---------|------|--------|--------------|
| 1.0 | 2026-12-30 | Initial version | AC-01 to AC-55 |
| 1.1 | 2026-12-30 | Compatibility with recent OpenAI models selected by environment variables: `reasoning_effort` allowlist widened with `minimal`; D2 422 rule for `temperature`/`top_p` replaced by forwarding (provider decides); BR-13 provider-parameter fallback with retry cap, cache, WARNING log and `reset()` clearing the cache; tolerant reading of `usage`, `content`, `refusal`, `finish_reason`, `model` (BR-09, BR-11); `max_completion_tokens` cap 4000 to 16000; timeout configurable with `LLM_TIMEOUT_SECONDS` (BR-07); new section 6.1 Model compatibility; test contract extended (outcome list fake, `BadRequestError` with code and param, cache reset); assumptions N9 to N16 added, D2, A1, N2, N5 amended. Removed (IDs retired, never reuse): AC-31 (was `minimal` gives 422), AC-33 and AC-34 (were 422 for `temperature`/`top_p` with effort other than `none`; replaced by AC-58, AC-59). Changed: AC-28 and AC-30 (cap 16000), AC-48 (error code made explicit, fake called once), AC-55 (`LLM_TIMEOUT_SECONDS` unset). Unchanged text, now mapped to amended rules: AC-35, AC-42. New: AC-56 to AC-82 | Removed: AC-31, AC-33, AC-34. Changed: AC-28, AC-30, AC-48, AC-55. New: AC-56 to AC-82 |
| 1.2 | 2026-12-30 | Tunable limits moved out of the code into environment-based settings (new section BR-14, new file `settings.py`): `LLM_TIMEOUT_SECONDS`, `LLM_DEFAULT_MAX_COMPLETION_TOKENS`, `LLM_MAX_COMPLETION_TOKENS_CAP`, `LLM_DEFAULT_REASONING_EFFORT`, `LLM_MAX_RETRIES`, validated at startup. Human decision: an invalid `LLM_TIMEOUT_SECONDS` fails loudly at startup instead of silently falling back to 60 (BR-07, N13 rewritten). `ChatRequest` default and upper limit of `max_completion_tokens` and default `reasoning_effort` come from the settings (cap checked at validation time, 422 kept). BR-13 retry cap from `LLM_MAX_RETRIES`. Startup INFO log of the five values. Test contract: `settings.load()` and `SettingsError`, conftest clears the tunables and reloads. Section 6.1, NFR-01, NFR-03 (full `.env.example` content), NFR-06 updated. Assumptions N2, N12, N13, A1 amended; N17 to N22 added. Retired (IDs never reused): AC-81 (was `LLM_TIMEOUT_SECONDS=abc` falls back to 60) and AC-82 (was `0` falls back to 60); replaced by AC-83 to AC-85. Changed: AC-28, AC-30 (default settings, cap from BR-14), AC-55 (default from settings), AC-65 (default `LLM_MAX_RETRIES` explicit), AC-80 (set through `settings.load()`). New: AC-83 to AC-102 | Retired: AC-81, AC-82. Changed: AC-28, AC-30, AC-55, AC-65, AC-80. New: AC-83 to AC-102 |
