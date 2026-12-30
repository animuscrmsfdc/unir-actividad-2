# Security rules (scoped to this project)

The API is a chatbot: a few endpoints, no authentication, no database, and a single outbound call to
Azure AI Foundry. Only the rules below apply. Anything else (authentication, authorization, CORS,
security headers, rate limiting, SSRF, SQL, templates, file uploads) is **not applicable unless the
spec explicitly adds it**; do not implement it on your own. Based on OWASP API Top 10, OWASP Top 10
for LLM Applications and CWE Top 25.

**MUST** = mandatory, **SHOULD** = recommended unless justified.

## 1. Input validation (architect: put the limits in the spec; developer: implement them)

- MUST validate every body and path parameter with Pydantic (type, range, length, enum).
- MUST reject unknown fields in input models (`model_config = ConfigDict(extra="forbid")`) and never
  accept `id` from the client (mass assignment).
- MUST bound free text: the message has a non-empty minimum and a maximum length. The exact limits
  come from the spec; if it has none, record that as an open question.
- MUST use allowlists for any enum-like field; any other value gives 422.
- MUST NOT use `assert` for validation (stripped by `python -O`).

## 2. Azure AI Foundry and model output

- MUST read the Foundry endpoint, deployment name and credentials from environment variables
  (`pydantic-settings`); never hardcode, log or return them.
- MUST set a timeout on every Foundry call and catch its specific exceptions.
- MUST treat model output as untrusted text: never `eval`, `exec`, `pickle` or `shell=True` on it.
- MUST NOT let the client choose the endpoint, deployment or any file path.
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

Parametrized 422 cases: unknown field, `id` in the body, missing, empty or oversized message,
wrong JSON types.

## Review checklist (qa-tester)

- [ ] Input models: `extra="forbid"`, enums, length and range limits as in the spec, no client `id`.
- [ ] No `eval`/`exec`/`pickle`/`shell=True`; JSON only via `json`.
- [ ] No stack traces or exception text in responses; no bare `except`.
- [ ] No extra security features beyond the spec (CORS, auth, headers, rate limits...).
- [ ] No dependencies outside what the spec needs; nothing installed outside `.venv`.
