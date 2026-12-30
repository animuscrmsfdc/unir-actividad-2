# Development history

## 30/12/2026 — Client requirements imported

- **Trigger:** New Module 3 PDF assignment `PA01_act2.pdf`.
- **Who:** Main session (requirement/documentation setup).
- **Changes:** Created [client_request.md](./client_request.md) from the Spanish PDF using the existing
  client-request template schema. Appended the user prompt to [prompt_log.md](./prompt_log.md).
  Updated `AGENTS.md`, `CLAUDE.md`, runtime dependencies, and the `.claude` agents, skills,
  security rules, and refactor command for the OpenAI-compatible chatbot requirements. Narrowed
  `.claude/hooks/block-env.py` so it guards real environment-file access without blocking
  documentation text.
- **Decisions:** Azure AI Foundry/Azure OpenAI and direct OpenAI remain provider alternatives.
  The implementation must support `temperature`, `max_tokens`, and `top_p`.
- **Pending:** Architect human validation, then specification and task generation.
- **Validation:** Configuration and documentation changes; no implementation tests yet.

## 30/12/2026 — Requirements review (Claude)

- **Trigger:** Human asked Claude to review the Copilot requirement gathering and re-import the PDF.
- **Who:** Main session.
- **Changes:** Rewrote [client_request.md](./client_request.md): Spanish field names restored
  (`mensaje`, `historial`, `respuesta`), PDF details recovered (env setup, `llm_service` contract,
  optional HTML view, per-scenario parameter analysis) and an "Ambiguities detected" table added.
  Fixed `mypy app` (no such package), leftovers from the task-manager project (five endpoints,
  Foundry-only wording, README AI-assistant criterion), qa-tester client-deliverable checks (now the
  five Module 3 criteria), security rules (role allowlist in `historial`, token-spend limits, no
  client `id`), skeleton skill (`.env.example`).
- **Decisions:** Spanish API names follow the client; the README AI-assistant line was dropped because
  the PDF does not ask for it; `requirements*.txt` unchanged (`fastapi[standard]` already ships
  `httpx` and `jinja2`).
- **Pending:** Architect human validation; `.venv` is not created yet; hook and settings proposals
  (see report).
- **Validation:** Documentation and configuration only; no tests yet.

## 30/12/2026 — Fields translated to English

- **Trigger:** Trainer allows English; human asked to apply it to the API itself.
- **Who:** Main session.
- **Changes:** `mensaje`, `historial`, `respuesta`, `tokens_usados`, `modelo` became `message`,
  `history`, `response`, `tokens_used`, `model` in `client_request.md`, `AGENTS.md`, `CLAUDE.md`,
  architect, qa-tester, spec-template and security rules; hook variables `texto`/`patron` became
  `text`/`pattern`. Mapping table added to `client_request.md`; README must show English examples.
  The previous entries above keep the original Spanish names as history.
- **Decisions:** No Spanish aliases; `actmod3_nombre_apellido.zip` stays as the client's delivery name.
- **Pending:** Architect human validation.
- **Validation:** Documentation and configuration only.

## 30/12/2026 — Model and parameter decisions

- **Trigger:** Human answered the top ambiguity questions (parameters, model, provider, history).
- **Who:** Main session.
- **Changes:** `client_request.md` gained a "Decisions and assumptions" table (D1 to D4) and a shorter
  "Ambiguities still open" table; request fields are now `message`, `history`, optional
  `max_completion_tokens` and `reasoning_effort`. `AGENTS.md`, architect, qa-tester and security rules
  no longer reference `temperature`, `max_tokens` or `top_p`.
- **Decisions:** Model `gpt-6-luna` on Azure Foundry; `developer` role; auto provider selection.
  Luna rejecting `temperature`/`top_p` is unconfirmed by Microsoft (third-party reports).
- **Pending:** Remaining open ambiguities; one live check of the deployment before the spec is approved.
- **Validation:** Documentation and configuration only.

## 30/12/2026 — tokens_used decision

- **Trigger:** Human: `tokens_used` is a number.
- **Who:** Main session.
- **Changes:** D5 added to `client_request.md`; open ambiguity on token shape removed.
- **Decisions:** `tokens_used` is the integer `total_tokens`; breakdown goes to stats and logs.
- **Pending:** Remaining open ambiguities.
- **Validation:** Documentation only.

## 30/12/2026 — Ambiguities closed as PoC assumptions

- **Trigger:** Human: this is a proof of concept, remove unnecessary ambiguities and document risks.
- **Who:** Main session.
- **Changes:** `client_request.md`: open ambiguities replaced by accepted assumptions A1 to A4 with risk and revisit trigger, plus a manual-work note; architect agent updated.
- **Decisions:** Limits, provider error codes, persona and stats scope take the simplest option; no ambiguity left open.
- **Pending:** Architect human validation; one live check of the deployment.
- **Validation:** Documentation only.

## 30/12/2026 — Legacy parameters with reasoning effort none

- **Trigger:** Human found that Luna accepts `temperature`/`top_p` when `reasoning_effort` is `none`.
- **Who:** Main session.
- **Changes:** D2 rewritten; `temperature` and `top_p` restored as optional request fields, default effort `none`, 422 if sent with another effort. `AGENTS.md`, architect, qa-tester and security rules aligned.
- **Decisions:** Finding is human-supplied and unverified; live check still required.
- **Pending:** Live check; architect validation.
- **Validation:** Documentation only.

## 30/12/2026 — Consistency fixes and SDK check

- **Trigger:** Human asked to apply fixes 1 to 3 and the SDK check from the requirements review.
- **Who:** Main session.
- **Changes:** Token logging is now a MUST (security rules, D5, qa checklist); leftover `max_tokens`/`system` wording annotated in `client_request.md` with optimizations specific to the model; README must state the `system`/`developer` and `max_tokens`/`max_completion_tokens` mapping; developer and qa-tester check the installed `openai` SDK against `reasoning_effort` and `max_completion_tokens` with mypy.
- **Decisions:** No SDK pin now; the developer reports the version and only raises the minimum for a plain upgrade.
- **Pending:** Live check of the deployment; architect validation.
- **Validation:** Documentation only.

## 30/12/2026 — Python version

- **Trigger:** Human reported `python3 --version` is 3.13.18.
- **Who:** Main session.
- **Changes:** `AGENTS.md` fixes Python 3.13 for the `.venv`.
- **Decisions:** 3.13 (allowed by the client); 3.14 not used.
- **Pending:** Create `.venv` and install `requirements-dev.txt`; live check of the deployment.
- **Validation:** Documentation only.

## 30/12/2026 — Live check of gpt-6-luna and .venv

- **Trigger:** Human authorized one exceptional live check with their Azure credentials (budget under 1 USD) and asked for `.venv`.
- **Who:** Main session. Credentials were used from a temporary file in the scratchpad, never written to the project, then deleted; the prompt log stores the prompt with the key redacted.
- **Changes:** `.venv` created with Python 3.13.18 and `requirements-dev.txt` installed (openai 3.76.1, fastapi 0.170.6, pytest 9.2.0, mypy 2.5.0, ruff 0.17.8). D2 and D3 marked verified; allowlist for `reasoning_effort` fixed; A5 added (v1 endpoint with the plain `OpenAI` client).
- **Results:** 12 calls of a few tokens each (well under 1 USD). SDK type `ReasoningEffort` includes `none` and `xhigh`, so mypy should be clean.
- **Pending:** Rotate the API key (it appeared in the session); architect validation.
- **Validation:** Live calls only; no project tests yet.

## 30/12/2026 — Architect: spec, tasks and skeleton (v1.0 to v1.2)

- **Trigger:** Human asked to run the architect on a new branch, then to make the spec work with other recent OpenAI models and to move the tunable limits into configuration.
- **Who:** Architect agent (three runs); main session logged the prompts and applied the `AGENTS.md` changes the architect proposed.
- **Changes:** `docs/spec.md` v1.2 and `docs/tasks.md` (10 tasks); skeleton `main.py`, `llm_service.py`, `settings.py`, `tests/__init__.py`; `AGENTS.md` lists `settings.py` in the structure and the mypy command; the human created the environment template file.
- **Decisions:** wider `reasoning_effort` allowlist; no 422 for `temperature`/`top_p` with a reasoning effort; fallback that retries without an unsupported parameter (BR-13); five tunables (timeout, default and cap of `max_completion_tokens`, default effort, retries) in environment settings validated at startup, invalid values fail loudly (BR-14). 97 active ACs (AC-01 to AC-102; AC-31, AC-33, AC-34, AC-81, AC-82 retired).
- **Pending:** Human validation of the spec; tester; developer; qa-tester; `/refactor`; README (human, live credentials); `.claude` agent and command files may still list the four-file mypy command.
- **Validation:** Documentation and stubs only; no tests run.
