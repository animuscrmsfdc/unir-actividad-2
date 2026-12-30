# Tasks — Conversational chatbot API

Implementation order. Spec: `docs/spec.md` (version 1.2). Tests are written by the tester before the developer tasks. Version 1.1 added T-05 and T-06; version 1.2 adds T-03 Settings and renumbers the later tasks (README is now T-10).

Removed ACs (never reused): AC-31, AC-33, AC-34, AC-81, AC-82.

## T-01 Empty skeleton (architect, done)
- **What:** Create the importable empty project so tests fail on assertions, not on `ImportError`.
- **Files:** `main.py`, `llm_service.py` (only `configure` and `reset` stubs), `settings.py` (only `SettingsError` and a `load` stub, added in 1.2), `tests/__init__.py`, `.env.example`, `requirements.txt`, `requirements-dev.txt`.
- **Criteria:** none (structure, NFR-01, NFR-03). The human creates or updates `.env.example` with the content of NFR-03.
- **Done when:** `from main import app` works and `llm_service.configure`, `llm_service.reset`, `settings.load` and `settings.SettingsError` exist.

## T-02 Tests (tester)
- **What:** Write `tests/conftest.py` (fake client with outcome list, `BadRequestError` builder with code and param, env, tunables cleared and `settings.load()` reloaded, reset per spec section 8) and tests for every AC.
- **Files:** `tests/conftest.py`, `tests/test_chat.py`, `tests/test_validation.py`, `tests/test_stats.py`, `tests/test_errors.py`, `tests/test_provider.py`, `tests/test_fallback.py`, `tests/test_robustness.py`, `tests/test_settings.py`.
- **Criteria:** AC-01 to AC-30, AC-32, AC-35 to AC-80, AC-83 to AC-102 (all current ACs).
- **Done when:** every AC has at least one test and all fail for an assertion reason, not an import error.

## T-03 Settings (developer)
- **What:** Implement `settings.py`: read the five tunables from `os.environ`, trim, apply defaults for unset or empty values, validate in the BR-14 order with the exact `SettingsError` messages, keep the active settings (a failed load keeps the previous ones), log the INFO record from logger `settings`, and return the settings object.
- **Files:** `settings.py`.
- **Criteria:** AC-83 to AC-91, AC-93, AC-94, AC-101, AC-102.
- **Done when:** the settings tests pass with `settings.load()` alone (no app involved).

## T-04 Schemas (developer)
- **What:** Implement `HistoryMessage`, `ChatRequest` (fixed limits, `max_completion_tokens` validated against the active cap of `settings` at validation time with a minimum of 1, allowlist with `minimal`, `extra="forbid"`, no combination rule between `temperature`/`top_p` and `reasoning_effort`, null handling), `ChatResponse`, `StatsResponse`.
- **Files:** `schemas.py`.
- **Criteria:** AC-08 to AC-30, AC-32, AC-35, AC-56 to AC-59, AC-95, AC-96 (validation part).
- **Done when:** invalid bodies give 422 once the router uses the models, the combinations of AC-58 and AC-59 pass validation, and a custom cap moves the 422 boundary after `settings.load()`.

## T-05 LLM service core (developer)
- **What:** Implement lazy provider selection and client creation (D1, A5) with the timeout from `settings`, model name resolution, message building, the `chat.completions.create` call with BR-03 parameters (defaults from `settings`), error mapping (BR-08), the in-memory counter, the INFO token log (BR-10), `configure` and `reset`.
- **Files:** `llm_service.py`.
- **Criteria:** AC-01 to AC-07, AC-35 to AC-55, AC-80, AC-97, AC-98.
- **Done when:** service-level behavior matches BR-01 to BR-06, BR-08, BR-10, BR-12 with the fake client and the defaults of BR-03 follow the settings.

## T-06 Provider-parameter fallback (developer)
- **What:** Implement BR-13: on `BadRequestError` with code `unsupported_parameter` or `unsupported_value`, adjust (drop `reasoning_effort`/`temperature`/`top_p`, `max_completion_tokens` to `max_tokens`, `developer` to `system`), at most `LLM_MAX_RETRIES` retries from `settings`, never the same adjustment twice, per-process cache applied before the first attempt, one WARNING `llm_adjustment parameter=<name>` per adjustment, `reset()` clears the cache, final error mapped by BR-08.
- **Files:** `llm_service.py`.
- **Criteria:** AC-48, AC-58, AC-59, AC-60 to AC-73, AC-99, AC-100.
- **Done when:** the fallback tests pass: single adjustments, cap exhausted gives 502 after exactly 4 calls with the default cap, 2 calls with `LLM_MAX_RETRIES=1`, 1 call with 0, no repeat, cache across requests, cache cleared by `reset()`, no prompt or provider text in logs, failed attempts not counted in stats.

## T-07 Output robustness (developer)
- **What:** Implement tolerant reading of the provider answer (missing or null `usage` as 0, non-string `content` as `""`, refusal and `length` WARNING `llm_empty_response reason=<refusal|length>`, missing `model` falls back to the model sent).
- **Files:** `llm_service.py`.
- **Criteria:** AC-42, AC-74 to AC-79.
- **Done when:** the robustness tests pass.

## T-08 Router and startup (developer)
- **What:** Implement `POST /chat` and `GET /chat/stats`, map service errors to the fixed HTTP errors; in `main.py` configure console logging at INFO (WARNING records of `llm_service` also visible), call `load_dotenv()`, then call `settings.load()` once so an invalid setting stops startup, then register the router.
- **Files:** `router_chat.py`, `main.py`.
- **Criteria:** AC-01 to AC-30, AC-32, AC-35 to AC-80, AC-83 to AC-102 (end to end), AC-92 in particular.
- **Done when:** `.venv/bin/python -m pytest -v` is green, `.venv/bin/python -m fastapi dev main.py` starts without credentials, and starts with an invalid `LLM_TIMEOUT_SECONDS` only to fail with the BR-14 message.

## T-09 Quality gates (developer)
- **What:** Run mypy and ruff and fix source issues.
- **Files:** project source files.
- **Criteria:** NFR-06.
- **Done when:** mypy on `main.py router_chat.py llm_service.py schemas.py settings.py` and `ruff check .` are clean.

## T-10 README (human)
- **What:** Write the README with live credentials: install and run, provider and model (and how to switch model through the environment variables), the five tunables and the startup failure on an invalid value, English examples, three scenarios with captures, token table from the log, cost estimate, two optimizations, role and parameter notes.
- **Files:** `README.md`, `.env.example` (content of NFR-03).
- **Criteria:** none (NFR-03, NFR-07, client criteria 4 and 5).
- **Done when:** every item of NFR-07 is present and `.env.example` lists the names of NFR-03.

## Coverage

- AC-01 to AC-07: T-02, T-05, T-08.
- AC-08 to AC-30, AC-32: T-02, T-04, T-08.
- AC-35: T-02, T-04, T-05, T-08.
- AC-36 to AC-47, AC-49 to AC-54: T-02, T-05, T-08.
- AC-48: T-02, T-05, T-06, T-08.
- AC-55, AC-80: T-02, T-03, T-05, T-08.
- AC-42: T-02, T-05, T-07, T-08.
- AC-56, AC-57: T-02, T-04, T-08.
- AC-58, AC-59: T-02, T-04, T-06, T-08.
- AC-60 to AC-73: T-02, T-06, T-08.
- AC-74 to AC-79: T-02, T-07, T-08.
- AC-83 to AC-91, AC-93, AC-94, AC-101, AC-102: T-02, T-03, T-08.
- AC-92: T-02, T-03, T-08.
- AC-95, AC-96: T-02, T-03, T-04, T-08.
- AC-97, AC-98: T-02, T-03, T-05, T-08.
- AC-99, AC-100: T-02, T-03, T-06, T-08.
