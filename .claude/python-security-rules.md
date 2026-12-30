# Security rules (scoped to this project)

The API is a chatbot: a few endpoints, no authentication, no database, and a single outbound call to
OpenAI, Azure OpenAI, or Azure AI Foundry. Only the rules below apply. Anything else (authentication, authorization, CORS,
security headers, rate limiting, SSRF, SQL, templates, file uploads) is **not applicable unless the
spec explicitly adds it**; do not implement it on your own. Based on OWASP API Top 10, OWASP Top 10
for LLM Applications and CWE Top 25.

**MUST** = mandatory, **SHOULD** = recommended unless justified.

## 1. Input validation (architect: put the limits in the spec; developer: implement them)

- MUST validate every body and path parameter with Pydantic (type, range, length, enum).
- MUST reject unknown fields in input models (`model_config = ConfigDict(extra="forbid")`), so the
  client cannot inject parameters such as `model` or `max_tokens`. The only model parameters are `temperature` and `top_p` (range-checked, accepted only with `reasoning_effort` `none`), `max_completion_tokens` and `reasoning_effort`.
- MUST bound free text: the message has a non-empty minimum and a maximum length. The exact limits
  come from the spec; if it has none, record that as an open question.
- MUST use allowlists for any enum-like field; any other value gives 422. In `history` only the
  roles `user` and `assistant` are accepted: a client `system`, `developer` (or any other) role gives 422, so the
  client cannot override the assistant definition (prompt injection).
- MUST bound `history` (number of items and length of each content), cap `max_completion_tokens` and allowlist `reasoning_effort`, with server
  defaults: unbounded input is unbounded token spend
  (OWASP LLM10). The exact limits come from the spec.
- MUST NOT use `assert` for validation (stripped by `python -O`).

## 2. OpenAI-compatible provider and model output

- MUST read the provider endpoint, deployment name and credentials from environment variables
  loaded with `python-dotenv`; never hardcode, log or return them.
- MUST set a timeout on every provider call and catch its specific exceptions.
- MUST treat model output as untrusted text: never `eval`, `exec`, `pickle` or `shell=True` on it.
- MUST NOT let the client choose the endpoint, deployment or any file path.
- MUST NOT put the API key in logs, responses, `/chat/stats` or error messages.
- MUST log the token counts (`prompt_tokens`, `completion_tokens`, `total_tokens`) of every successful call, with no prompt or reply content: the README token table is built from this log (`docs/client_request.md` D5). The spec fixes the format and destination.
- SHOULD NOT log full prompts or replies.

## 3. Errors

- MUST return the status codes and messages defined in the spec; never expose stack traces,
  internal paths or exception text in a response.
- MUST NOT use a bare `except:` or `except Exception: pass`; catch specific exceptions.
- SHOULD NOT log full request bodies.

## 4. Output

- SHOULD return only the response fields defined in the spec (output model separate from input; in the
  refactor phase via `response_model`).

## 5. Dependencies and environment

- MUST install only into `.venv` and add only dependencies the spec needs, unpinned as in `AGENTS.md`.
- MUST NOT commit local secret files (see `.gitignore`); never read or write them.

## 6. Security tests (tester, only for limits stated in the spec)

Parametrized 422 cases: unknown field, missing, empty or oversized `message`, oversized or too long
`history`, `system` or `developer` role inside `history`, `temperature`/`top_p` out of range or sent with a `reasoning_effort` other than `none`, `max_completion_tokens` above the cap, `reasoning_effort` outside the allowlist, wrong JSON types.

## Review checklist (qa-tester)

- [ ] Input models: `extra="forbid"`, role allowlist in `history`, length and range limits as in the spec.
- [ ] No `eval`/`exec`/`pickle`/`shell=True`; JSON only via `json`.
- [ ] No stack traces or exception text in responses; no bare `except`.
- [ ] No key, endpoint or deployment hardcoded; nothing secret in logs or responses.
- [ ] Token counts are logged per successful call, without content.
- [ ] No extra security features beyond the spec (CORS, auth, headers, rate limits...).
- [ ] No dependencies outside what the spec needs; nothing installed outside `.venv`.
