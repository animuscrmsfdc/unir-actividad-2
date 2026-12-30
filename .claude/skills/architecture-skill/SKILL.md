---
name: architecture-skill
description: Creates the empty skeleton of a Python/FastAPI chatbot project (main, router, LLM service, schemas, tests) so the tests can import the project and fail on an assertion, not on an ImportError. Use it after generating spec.md and tasks.md, or when asked to create the project folder structure.
---

# Empty FastAPI skeleton

The full folder structure is in `AGENTS.md` ("Project structure" section). Here only the minimum is
created so the tests can **import** the project and fail for the right reason (an assertion), not
with an `ImportError`.

## Files

- `tests/__init__.py`: empty.
- `.env.example`: variable names with empty values (Azure and direct OpenAI), as fixed by the spec.
- `main.py`:

```python
from fastapi import FastAPI

app = FastAPI(title="...")
```

- `llm_service.py` may include only a configure/reset test contract if the spec includes it:

```python
def configure(client):
    pass


def reset():
    pass
```

`configure` and `reset` are only created if the spec includes them in its "Test contract": the
tests need them and without them they would fail with `AttributeError` instead of an assertion.

Replace `"..."` with the real title of the API. Nothing else: no models, no endpoints, no
`router_chat.py`, `schemas.py`, no logic in `llm_service.py`, no `tests/conftest.py` and no tests
(those belong to the tester and the developer). No type annotations, comments or docstrings
(`AGENTS.md` rules).
