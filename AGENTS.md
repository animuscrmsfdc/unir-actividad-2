# Conversational chatbot with FastAPI and an OpenAI-compatible LLM

A conversational chatbot exposed as a FastAPI service and backed by a model deployed in Azure AI
Foundry, Azure OpenAI Service, or the direct OpenAI API. Deliverable 2 (Module 3). The client's requirements are in `docs/client_request.md`. The
project follows **SDD** (Spec-Driven Development): the spec is the single source of truth and every
change enters through the spec, never through the code.

## Workflow (SDD with subagents)

```text
architect -> [human OK] -> tester -> [human OK] -> developer -> [human OK] -> qa-tester -> [human OK] -> /refactor
```

- A human validates each step before the next. An agent never invokes the next one on its own.
- If a requirement changes: first `docs/spec.md` (and `docs/tasks.md`), then tests, then code.
- If a test or the spec looks wrong, the agent that notices **stops and explains it**; it does not
  fix it in an area that is not its own.

| Agent      | May write to                                                         | Never touches            |
| ---------- | -------------------------------------------------------------------- | ------------------------ |
| architect  | `docs/spec.md`, `docs/tasks.md`, `requirements.txt`, empty skeleton  | `docs/client_request.md` |
| tester     | `tests/`                                                             | project source, `docs/`  |
| developer  | project source files and `requirements.txt` when needed             | `tests/`, `docs/`        |
| qa-tester  | nothing (read-only, report in the reply)                             | everything               |
| refactorer | project source files                                                | `tests/`, `docs/`        |

`docs/client_request.md` is the client's input; nobody modifies it. Agents are defined in
`.claude/agents/`; `/refactor` launches the refactorer.

## Environment

- Python 3.13 (the client allows 3.13 or 3.14; the human's interpreter is 3.13.18, so create `.venv` with `python3.13`). Everything is installed in the project's `.venv`; **never** global `pip` or `sudo`.
- Every agent shell command runs in a fresh shell: always call the venv interpreter by path
  (`.venv/bin/python`; Windows `.venv\Scripts\python`). Examples below use the Linux/macOS path.
- Dependencies, unpinned: `requirements.txt` = `fastapi[standard]`, `openai`, and `python-dotenv`;
  `requirements-dev.txt` = `-r requirements.txt`, `pytest`, `mypy`, `ruff`.
- Azure/OpenAI endpoint, deployment name and credentials come from environment variables loaded
  with `python-dotenv`, never from code or git; local secret files stay git-ignored.

| Action          | Command                                                        |
| --------------- | -------------------------------------------------------------- |
| Install         | `.venv/bin/python -m pip install -r requirements-dev.txt`      |
| Start the API   | `.venv/bin/python -m fastapi dev main.py` (/docs)              |
| Tests           | `.venv/bin/python -m pytest -v` (never bare `pytest`)          |
| Type check      | `.venv/bin/python -m mypy main.py router_chat.py llm_service.py schemas.py settings.py` |
| Lint            | `.venv/bin/python -m ruff check .` |

## Project structure

```text
AGENTS.md  CLAUDE.md  README.md  requirements.txt  requirements-dev.txt
.claude/                   # settings.json, hooks/, agents/, commands/refactor.md, skills/, python-security-rules.md
docs/                      # client_request.md (input), spec.md, tasks.md (architect), prompt_log.md, dev-history.md
main.py                    # application startup and router registration
router_chat.py             # POST /chat and GET /chat/stats
llm_service.py             # OpenAI or Azure OpenAI client and chat completion call
schemas.py                 # Pydantic request and response models
settings.py                # tunable limits read from environment variables (load, SettingsError)
.env.example               # environment variable template with no real values
tests/                     # pytest + TestClient tests with the LLM client mocked
```

## General rules

- Language: code and docs in English; identifiers without accents. API field names are
  English: `message`, `history`, `response`, `tokens_used`, `model` (the PDF writes `mensaje`,
  `historial`, `respuesta`, `tokens_usados`, `modelo`; the trainer allows translating them).
  The model parameters are `max_completion_tokens` and `reasoning_effort`, plus `temperature` and `top_p` only when `reasoning_effort` is `none` (gpt-6-luna; `max_tokens` is not sent, see `docs/client_request.md` D2).
  Enum values (if any) are lowercase `snake_case` English.
- On a client ambiguity, **do not invent**: record it in `docs/spec.md` (open questions), pick the
  simplest option and mark it as an assumption. If a human is available, ask first.
- Acceptance criteria have stable `AC-xx` IDs, used in `docs/tasks.md` and tests; never reuse a removed ID.
- Never modify a test to make it pass; if it looks wrong, stop and explain.
- Do no more than the spec asks: no database, no extra endpoints, no authentication unless the spec adds them.
- Tests never call Azure AI Foundry or OpenAI: `conftest.py` replaces the client with a fake and resets state per test.
- Security: follow `.claude/python-security-rules.md` (scoped to this project; features it lists as
  not applicable are not built unless the spec adds them).
- Delivery: the project with `requirements.txt` and `README.md`, without `.venv`/`venv`, `.git`,
  `__pycache__` or local secret files. The README (written by the human, it needs live credentials)
  holds what the client grades: install and run steps, provider and model, three scenarios (technical,
  creative, practical advice) with prompt, `temperature`/`top_p`/`max_completion_tokens`/`reasoning_effort`, response and capture,
  a token table per call, a cost estimate from the provider calculator and two optimizations.
  Agents never write it or call the real provider.
- **Prompt log**: store every prompt the user sends in `docs/prompt_log.md`, appended chronologically.
  Each entry is a heading `## DD/MM/YYYY HH:mm` (local time, from `date '+%d/%m/%Y %H:%M'`, never
  guessed) followed by the prompt verbatim. Do it first when handling each prompt. Only the main
  session writes the log; subagents do not.
- **Development history**: at the end of every cycle (agent step, spec change, fix or maintenance),
  the main session adds it to `docs/dev-history.md`: what triggered it, who did what, decisions,
  results (tests, mypy, ruff) and the PR/commit. Update the pending list and the final results too.
- Each agent ends with a short report: what it created or changed, and test results if it ran them.

## Development rules (developer)

The code is deliberately "bare"; `/refactor` adds full typing and docs later. Do not anticipate them.

- Annotations **only** where FastAPI/Pydantic need them: model fields (`title: str = Field(...)`)
  and endpoint parameters (path, query, body).
- No return annotations, no annotations on helpers, `llm_service.py` or variables.
- No docstrings or explanatory comments.
- No `response_model`, `Annotated`, or explicit `Query()`/`Path()`.
- Direct, readable code; no abstractions the spec does not ask for.

## Refactor rules (refactorer, tests green before and after)

- Add full typing (returns, helpers, `llm_service.py`), `Annotated` with `Query()`/`Path()`,
  `response_model`, and short docstrings on modules, classes and public functions.
- No behavior change: do not touch routes, status codes, messages or model semantics; do not modify `tests/`.
- Exit criteria: `pytest` unchanged and mypy clean on `main.py router_chat.py llm_service.py schemas.py settings.py`.
- If a change alters behavior, breaks a test or reveals a spec error, do not apply it: report it as
  an "out-of-scope proposal" and resolve it through the normal flow (architect -> tester -> developer).
