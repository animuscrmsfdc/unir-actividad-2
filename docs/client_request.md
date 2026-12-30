# Client request: Intelligent chatbot with an LLM over FastAPI (Module 3, Deliverable 2)

Source: `PA01_act2.pdf` (Programa Avanzado en Inteligencia Artificial para Programar). Individual practical case.

## Context

This deliverable implements a conversational chatbot reachable through a REST API. It is built with
Python 3.13 or 3.14 and FastAPI, and connects to a language model deployed in Azure AI Foundry or
Azure OpenAI Service (direct OpenAI is also accepted) through the `openai` SDK, which is compatible
with both providers. The goal is to practice integration with a modern LLM, secure credential
management, token consumption control and the effect of model parameters on the answers.

## Objectives

- Deploy a model in Azure AI Foundry or Azure OpenAI Service (or use the OpenAI API) and obtain the
  required credentials.
- Build a FastAPI API with a `POST /chat` endpoint that keeps a conversation with the model.
- Load credentials from a dotenv file with `python-dotenv`, never hardcoded in the code.
- Customize the chatbot with a `system` message and the `temperature`, `max_tokens` and `top_p`
  parameters (PDF wording; this project uses a `developer` message and `max_completion_tokens`, see D2 and D3).
- Record and expose token consumption (input, output and total) for every LLM call.
- Document at least three use cases with their prompts and responses.

## Business requirements

### Project structure

Minimum structure:

- `main.py`: application startup and router registration.
- `router_chat.py`: `POST /chat` and `GET /chat/stats` endpoints.
- `llm_service.py`: wraps the OpenAI or Azure OpenAI client and the `chat.completions.create` call.
- `schemas.py`: Pydantic request and response models of the chat.
- `.env.example`: environment variable template with no real values.

Environment (given by the client as guidelines): virtual environment created with
`python -m venv .venv`, dependencies installed with `pip install fastapi[standard] openai python-dotenv`.

### Credentials and provider configuration

A dotenv file (the real one is never delivered; `.env.example` is its template) holds the Azure
values `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_DEPLOYMENT` and
`AZURE_OPENAI_API_VERSION`, or the equivalent OpenAI ones. The model may be any chat model currently
available in the provider catalog.

`llm_service.py` creates an `AzureOpenAI` (or `OpenAI`) client from the environment variables and
exposes a function that receives the list of messages and returns the model answer together with the
token breakdown (`prompt_tokens`, `completion_tokens`, `total_tokens`).

### Chat endpoint

`POST /chat` receives a JSON object with:

| Field | Type | Required | Description |
| ----- | ---- | -------- | ----------- |
| `message` | string | Yes | New user message |
| `history` | list of messages | No | Previous conversation messages |
| `temperature` | number | No | Sampling temperature; only with `reasoning_effort` `none` (D2) |
| `top_p` | number | No | Nucleus sampling; only with `reasoning_effort` `none` (D2) |
| `max_completion_tokens` | integer | No | Output token limit (PDF: `max_tokens`, see D2) |
| `reasoning_effort` | string | No | Reasoning effort of the model, `none` by default (D2) |

The endpoint:

- Builds the message list: an instruction message that defines the assistant (`system` in the PDF, `developer` here, decision D3), the previous `user` and
  `assistant` messages from `history`, and the current `message` as a `user` message.
- Calls the model with configurable parameters. The PDF names `temperature`, `max_tokens` and `top_p`; this project sends `max_completion_tokens` instead of `max_tokens`, adds `reasoning_effort`, and sends `temperature` and `top_p` only when `reasoning_effort` is `none` (decision D2).
- Returns:

| Field | Description |
| ----- | ----------- |
| `response` | Assistant answer text |
| `tokens_used` | Total tokens of the call, an integer (decision D5) |
| `model` | Model or deployment used |

Language note: the PDF names these fields in Spanish and this project translates them to English
(the trainer allows it). `temperature`, `max_tokens`, `top_p` and the token breakdown keys are
English in the PDF already.

| PDF (Spanish) | This project |
| ------------- | ------------ |
| `mensaje` | `message` |
| `historial` | `history` |
| `respuesta` | `response` |
| `tokens_usados` | `tokens_used` |
| `modelo` | `model` |

Because a grader may expect the Spanish names, the README must document how to call the API with
English request examples (curl or HTTP client), including a body with `history`.

### Token statistics

`GET /chat/stats` shows the accumulated tokens consumed in the session. The counter may be kept in
memory or in a JSON file. Every LLM call records its `prompt_tokens`, `completion_tokens` and
`total_tokens`.

### Scenarios, README and cost

The client tests at least three distinct scenarios, documented in the `README.md`:

1. **Technical answer**: for example, how to create a server with Docker.
2. **Creative generation**: for example, a short poem about AI.
3. **Practical advice**: for example, programming book recommendations.

For each scenario the README states the prompt, the parameters used (`temperature`, `top_p`,
`max_completion_tokens`, `reasoning_effort`; the PDF lists `temperature`, `max_tokens`, `top_p`), the response obtained, a console or HTTP client capture, and how the parameters affect the
result. The README also contains:

- Installation and run instructions.
- Request and response examples with the English field names (`message`, `history`, `response`, `tokens_used`, `model`).
- The provider and model (deployment) used.
- A table with the token breakdown of each call (built from the per-call log of D5).
- One sentence explaining that the assistant-defining message uses the `developer` role where the PDF and rubric say `system` (D3), and that `max_completion_tokens` replaces `max_tokens` (D2).
- A cost-per-query estimate based on the provider's price calculator.
- At least two optimizations (the PDF suggests reducing `max_tokens` or using a cheaper model for
  simple tasks; for this model: lower `max_completion_tokens`, `reasoning_effort` `none` instead of
  a reasoning effort, or a cheaper deployment for simple prompts). Reasoning tokens are billed as
  output, so the estimate must use the provider's official price calculator.

### Optional (not graded)

A minimal HTML view with a chat form (Jinja2), or Flask instead of FastAPI with the same
architecture. This project uses FastAPI and does not build the HTML view unless the spec adds it.

## Deliverable

A file `actmod3_nombre_apellido.zip` with the source code, `requirements.txt`, `.env.example` and
`README.md` (installation and run instructions, model and provider, the three scenarios with prompt,
parameters, response and captures, token table per call, cost optimization proposal). The dotenv file
with real keys must not be included.

## Evaluation criteria (10 points, 2 per criterion)

1. **Credentials in dotenv and LLM client**: `.env.example` exists, credentials are loaded from the dotenv file with `python-dotenv`, no keys are hardcoded, and the provider client is created correctly.
2. **Working `POST /chat` endpoint**: accepts `message` and `history`, builds the messages with a `system` role (`developer` here, D3), calls the model and returns the assistant answer.
3. **`GET /chat/stats` endpoint with tokens**: every LLM call records `prompt_tokens`, `completion_tokens` and `total_tokens`, and `GET /chat/stats` returns the session accumulated values.
4. **Three scenarios documented in the README**: technical, creative and practical advice, each with prompt, parameters, response and capture.
5. **Cost estimate and two optimizations**: the README shows a cost estimate based on the provider calculator and proposes at least two concrete optimizations.

## Decisions and assumptions (added by the requirements review, not client text)

Taken by the human on 30/12/2026; the architect copies them into `docs/spec.md`.

| ID | Decision | Impact and risk |
| -- | -------- | --------------- |
| D1 | Provider is chosen automatically: Azure OpenAI / Foundry when `AZURE_OPENAI_ENDPOINT` is set, otherwise direct OpenAI with `OPENAI_API_KEY` and `OPENAI_MODEL` (names assumed, the PDF says "the equivalents"). `.env.example` lists both groups. | A grader with only OpenAI keys still works. Risk: a stale Azure endpoint silently wins over OpenAI keys. |
| D2 | Model is `gpt-6-luna` on Azure AI Foundry (reasoning model). The API sends `max_completion_tokens` (instead of `max_tokens`) and `reasoning_effort`. Human-supplied finding (not verified by the review): on GPT-6 Luna, Sol and 6.1 Terra the legacy parameters `temperature` and `top_p` are accepted only when `reasoning_effort` is `none`. Rule: `reasoning_effort` defaults to `none`; `temperature` and `top_p` are optional request fields passed to the model only in that mode; with any other `reasoning_effort` the request is rejected with 422 if it carries `temperature` or `top_p` (the model call never receives them). `max_completion_tokens` and `reasoning_effort` are optional request fields with server defaults and caps; the allowed `reasoning_effort` values are fixed by the spec after one live check of the deployment. | Keeps the PDF request (`message`, `history`, `temperature`) working: a grader sending `temperature` succeeds with the default. Risks: the finding is unverified, so a live check must confirm `none` plus `temperature`/`top_p`, and `max_completion_tokens` in `none` mode, or the first real call returns 400; `temperature` with a reasoning effort other than `none` returns 422, which a grader may not expect; criterion 4 must show the effect of `temperature`, `top_p` and `max_completion_tokens` in `none` mode, and of `reasoning_effort` separately. **Verified live on 30/12/2026** (deployment `gpt-6-luna`, response model `gpt-6-luna-2026-09-22`): `none` + `temperature` 0.7 + `top_p` 0.9 + `max_completion_tokens` gives 200; `reasoning_effort` `low` + `temperature` 0.7 gives 400 ("only the default (1) value is supported"); `low` + `top_p` gives 400 ("not supported"); `max_tokens` gives 400 ("use `max_completion_tokens`"); `low`, `medium`, `high`, `xhigh` give 200 and `minimal` or any other value gives 400. Allowed `reasoning_effort` values: `none`, `low`, `medium`, `high`, `xhigh`. |
| D3 | The instruction message that defines the assistant uses the `developer` role (Microsoft documents it as equivalent to `system` for reasoning models). The client may send only `user` and `assistant` items in `history`; any other role gives 422. | The PDF and rubric say `system`. Risk: a rubric reader looks for `system`; the README must state the mapping. Unconfirmed for Luna: if the live check shows `system` works, the human may switch back. **Verified live:** the deployment also accepts `system` (200 with `none`), so both roles work; `developer` stays as decided, and switching back to the rubric's literal `system` is possible with no technical cost. |
| D4 | Shape of each `history` item: `{"role": "user" or "assistant", "content": str}` (OpenAI format). | A different shape from a grader gives 422 on criterion 2. |
| D5 | `tokens_used` in the `POST /chat` response is a single integer: the call's `total_tokens`. The full breakdown (`prompt_tokens`, `completion_tokens`, `total_tokens`) is recorded on every call, added to the `GET /chat/stats` counter and logged per call on the console (counts only, no content); the log is mandatory because the README table depends on it. | The PDF says only "tokens_usados" while the README needs a per-call breakdown table: without the log, the table can only be rebuilt from stats differences between calls. Risk: a grader expecting an object gets a number. |

## Accepted assumptions (proof of concept)

This project is a proof of concept, so the remaining PDF gaps are not escalated: each takes the
simplest option below. The architect copies them into `docs/spec.md` as assumptions (ACs that depend
on them are marked `(assumption)`). No ambiguity remains open. The numbers are starting values the
architect may adjust, not client requirements.

| ID | Gap in the PDF | Assumption taken | Risk or impact if wrong (for future reference) | Revisit when |
| -- | -------------- | ---------------- | ---------------------------------------------- | ------------ |
| A1 | Input and output limits are not given | `message` 1 to 2000 characters; `history` at most 20 items, each `content` 1 to 2000 characters; `temperature` 0 to 2 and `top_p` 0 to 1 (only with `reasoning_effort` `none`); `max_completion_tokens` default 2000 and cap 4000; `reasoning_effort` allowlist `none`, `low`, `medium`, `high`, `xhigh` (verified live), default `none` | Too low a cap: a reasoning model spends the budget on reasoning and returns an empty or truncated `response`. Too high: higher cost per call. No limits at all: unbounded token spend (OWASP LLM10). | Real scenarios return empty or truncated answers, or the cost table looks too high |
| A2 | Behavior on provider failures is not given | Timeout gives 504, rate limit gives 429, content filter gives 400, any other provider error gives 502; body `{"detail": "<fixed generic message>"}`, no provider text; failed calls do not change the stats | A grader may expect a different code. Leaking provider text would expose internals (endpoint, deployment). | A real error is hit during the live run, or the trainer asks for other codes |
| A3 | System prompt text and answer language are not given | One short fixed assistant persona in the instruction message; the model answers in the language of the user message | The three scenarios (technical, creative, advice) may all share a persona that suits one better than the others; the README can only show the persona's effect, not a per-scenario one. | Scenario answers look off-topic or too generic |
| A4 | "Session" for `GET /chat/stats` is not defined; reasoning tokens are not mentioned | Process-wide in-memory counter, reset on restart, updated only on successful calls; `completion_tokens` is the provider's value as returned (for reasoning models it includes reasoning tokens) | Stats are lost on restart and shared by all callers. The cost estimate can look higher than visible answer length suggests because reasoning tokens are billed as output. Concurrent requests could race on the counter. | A restart-surviving or per-user counter is requested |
| A5 | The provided endpoint is the Azure v1 URL (`https://<resource>.openai.azure.com/openai/v1`); the PDF expects an `AzureOpenAI` client with `AZURE_OPENAI_API_VERSION` | The Azure client is built with the plain `OpenAI` client and `base_url` set from `AZURE_OPENAI_ENDPOINT`; `AZURE_OPENAI_API_VERSION` stays in `.env.example` as optional and unused with a v1 endpoint, and the deployment name is sent as `model` | A rubric reader looking for `AzureOpenAI` finds `OpenAI` instead; the README must explain it. If the endpoint is not a v1 URL, `AzureOpenAI` with the API version is needed. | The grader or trainer insists on `AzureOpenAI`, or the endpoint changes |

## Manual work outside the agents

Screenshots or console captures, the real scenario responses, the token table per call (from the
per-call log of D5) and the price-calculator estimate need live credentials, so the human writes them
in the README. Tests never call the provider.
