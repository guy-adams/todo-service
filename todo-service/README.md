# ToDo Service

A small, versioned REST microservice for managing ToDo items, with a companion
command-line client. Built with **FastAPI** + **uvicorn** (API), **click** +
**httpx** (CLI), and **pytest** (tests). Implemented against `build/unified-spec.md`.

## Features

- Resource-oriented, versioned API under `/v1/todos` with correct HTTP verbs and
  status codes (`201`/`200`/`204`/`400`/`401`/`404`).
- `POST` create, `GET` list (paginated), `GET` search (text + `completed` filter),
  `GET` by id, `DELETE` by id.
- **Auth**: create and delete require a `Bearer` token; reads and `/health` are
  open. Tokens come from the environment — none are hard-coded, and the service is
  **fail-closed** (all writes rejected when no token is configured).
- **Input validation**: strict schema (pydantic v2), rejected unknown fields
  (no mass-assignment), enforced string/collection length limits, a request-body
  size cap, and injection-safe search (input is only ever treated as data).
- **Safe errors**: every error is a consistent `{"error", "message"}` envelope;
  stack traces and internal details are never leaked.
- OpenAPI at `/openapi.json`, interactive docs at `/docs`.

## Layout

```
todo-service/
├── src/todo_service/     # API package (importable as `todo_service`)
│   ├── app.py            # create_app() factory + body-size middleware
│   ├── main.py           # ASGI entrypoint: `todo_service.main:app`
│   ├── routes.py         # /v1/todos routes
│   ├── models.py         # pydantic request/response models
│   ├── store.py          # in-process, per-instance store
│   ├── auth.py           # server-side Bearer auth dependency
│   ├── settings.py       # env-sourced configuration (fail-closed)
│   ├── limits.py         # single source of truth for size/pagination limits
│   └── errors.py         # error envelope + exception handlers
├── cli/                  # click CLI (importable as `cli`; `python -m cli`)
├── tests/                # pytest suite (api, auth, validation, limits,
│                         #   contract/back-compat, errors, cli)
├── requirements.txt      # pinned deps (prebuilt wheels on CPython 3.11–3.14)
└── pyproject.toml
```

## Configuration

| Variable                  | Purpose                                   | Default                 |
| ------------------------- | ----------------------------------------- | ----------------------- |
| `TODO_API_TOKENS`         | Comma-separated valid API tokens (server) | *(none → writes 401)*   |
| `TODO_API_URL`            | Base URL used by the CLI                  | `http://127.0.0.1:8000` |
| `TODO_API_TOKEN`          | Bearer token used by the CLI              | *(none)*                |

No credentials are committed to source control; supply them via the environment.

## Limits (documented maxima)

`title` ≤ 200 chars (non-empty), `description` ≤ 2000, each `tag` ≤ 50, ≤ 20 tags,
search `q` ≤ 200, request body ≤ 64 KiB, default page size 20, max page size 100.

See the **## How to run** section (below, in the task output) for exact commands.
