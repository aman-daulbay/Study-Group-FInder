# Study Group Finder

CSS 225 Web Programming Fundamentals — final project, topic 6.

Students create study groups for a subject, others request to join, the organiser approves or rejects requests, members can see each other and leave. The organiser counts toward the group capacity, a user can have only one active membership per group, and approving a request can never exceed the capacity (even with concurrent requests).

## Features

- Registration, login (JWT), logout, Argon2 password hashing
- Study group CRUD (only the organiser can edit or delete)
- Subject filter (case-insensitive exact match)
- Join requests, organiser approval / rejection, cancel request, leave group
- Member list (organiser and approved members only), pending requests (organiser only)
- "My groups" page split by role and status
- Loading, success, empty and error states on every page; responsive from 360 px

Not included (out of scope): chat, shared documents, video meetings, automatic matching, email, uploads.

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | HTML, CSS, vanilla JavaScript (ES modules), Fetch API, async/await |
| Backend | Python 3.12, FastAPI, Pydantic v2 |
| Database | PostgreSQL 18, SQLAlchemy 2.x, Alembic |
| Security | Argon2 (argon2-cffi), JWT HS256 (PyJWT) |
| Tests | pytest, FastAPI TestClient, separate PostgreSQL test database |

All Python dependencies are pinned in `backend/requirements.txt`. FastAPI serves the frontend from `frontend/`, so the app runs on one origin and needs no CORS.

## ER diagram

```mermaid
erDiagram
    users ||--o{ study_groups : "organises"
    users ||--o{ memberships : "has"
    study_groups ||--o{ memberships : "has"

    users {
        int id PK
        varchar email UK "lowercased"
        varchar display_name
        varchar password_hash
        timestamptz created_at
    }
    study_groups {
        int id PK
        int organiser_id FK
        varchar title
        varchar subject "indexed lower(subject)"
        varchar description
        int capacity "CHECK 2..50"
        timestamptz created_at
        timestamptz updated_at
    }
    memberships {
        int id PK
        int group_id FK "UK(group_id,user_id)"
        int user_id FK
        varchar status "pending|approved|rejected|left"
        timestamptz created_at
        timestamptz updated_at
    }
```

Membership states: no row → `pending`; `pending` → `approved` / `rejected` (organiser) or `left` (user cancels); `approved` → `left`; `left` / `rejected` → `pending` (the same row is reused). Everything else returns 409. Occupied seats = number of `approved` memberships, including the organiser's.

## API (prefix `/api`)

| Method | Path | Who |
|---|---|---|
| POST | `/auth/register`, `/auth/login` | anyone |
| GET | `/auth/me`, `/me/groups` | logged in |
| GET / POST | `/groups?subject=`, `/groups` | logged in |
| GET | `/groups/{id}` | logged in |
| PATCH / DELETE | `/groups/{id}` | organiser |
| POST | `/groups/{id}/join`, `/groups/{id}/leave` | logged in (organiser cannot leave) |
| GET | `/groups/{id}/members` | organiser and approved members |
| GET | `/groups/{id}/requests` | organiser |
| POST | `/groups/{id}/requests/{membership_id}/approve`, `.../reject` | organiser |

Status codes: 201 created, 204 no content, 401 not logged in, 403 not allowed, 404 not found, 409 business rule conflict (full group, duplicate request, invalid transition), 422 invalid input. Errors are `{"detail": "..."}`. Full interactive docs at `/docs` when the app runs.

## Project structure

```
backend/
  app/
    core/       config, db session, security (JWT, Argon2), dependencies
    models/     SQLAlchemy models
    schemas/    Pydantic v2 request/response models
    services/   business rules (auth, groups, memberships)
    routers/    thin FastAPI routers under /api
    main.py     app, error handlers, security headers, static frontend
  alembic/      migrations
  scripts/      seed.py (demo data)
  tests/        pytest suite
frontend/       HTML pages, css/, js/
docker/         init script that creates the test database
```

## Setup

Requirements: [uv](https://docs.astral.sh/uv/) (installs Python 3.12 for you) and either Docker or a local PostgreSQL.

### 1. Configuration

```bash
cp .env.example .env
```

Edit `.env`: set a real `POSTGRES_PASSWORD` (and the same password inside both URLs) and a random `JWT_SECRET` of at least 32 characters, e.g. `python3 -c "import secrets; print(secrets.token_hex(32))"`. `.env` is git-ignored; never commit it.

### 2a. Database with Docker (recommended)

```bash
docker compose up -d
```

This starts PostgreSQL on host port **5433** and creates both `study_groups` and `study_groups_test` (the test database is created on the first start with an empty volume).

### 2b. Database without Docker (local PostgreSQL)

Use your local server (usually port 5432) and change the port in both URLs in `.env`:

```bash
psql -U postgres -c "CREATE USER sgf WITH PASSWORD 'your-password';"
psql -U postgres -c "CREATE DATABASE study_groups OWNER sgf;"
psql -U postgres -c "CREATE DATABASE study_groups_test OWNER sgf;"
```

### 3. Python environment

```bash
cd backend
uv venv --python 3.12 .venv
uv pip install -r requirements.txt
```

(Without uv: `python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt`.)

### 4. Migrations and demo data

```bash
cd backend
.venv/bin/alembic upgrade head          # create tables
.venv/bin/python -m scripts.seed        # optional: fictional demo data (clears the 3 tables first)
```

Roll back with `.venv/bin/alembic downgrade base`. Demo accounts: `alice@example.com`, `bob@example.com`, `carol@example.com`, `dave@example.com`, `erin@example.com`, all with the demo-only password `password123`.

### 5. Run

```bash
cd backend
.venv/bin/uvicorn app.main:app --port 8001
```

Open <http://127.0.0.1:8001/>. Interactive API docs: <http://127.0.0.1:8001/docs>.

## Tests

The tests use the separate database from `TEST_DATABASE_URL` and refuse to start if it is missing or equal to `DATABASE_URL`. They apply migrations to the test database themselves and truncate the tables before every test.

```bash
cd backend
.venv/bin/pytest -v
```

Covered: registration, login, 401 without token, group creation, 403 on another user's group, 422 invalid input, duplicate join, approve into a full group, two concurrent approvals for the last seat (real parallel sessions), rejoin after leaving, capacity below member count, a membership id from another group, organiser cannot leave, no password hashes or other users' emails in responses, database constraints (UNIQUE, CHECK, ON DELETE CASCADE).

## Security notes

- Passwords are stored only as Argon2 hashes; JWT is HS256 with a 30-minute lifetime and a secret from `.env`.
- The current user is always taken from the token, never from the request body. Ownership and role checks happen in the services.
- Approval and capacity changes lock the group row (`SELECT ... FOR UPDATE`) inside one transaction; `UNIQUE(group_id, user_id)` blocks duplicate memberships.
- The frontend writes data to the page only with `textContent` / `createElement` (no `innerHTML`).
- Unhandled errors return `{"detail": "Internal server error"}` without stack traces. Responses carry CSP, `X-Frame-Options` and `nosniff` headers.
- Known limitation: no login rate limiting.

## Team and contribution

| Member | Role | Main work (files / features) | Merge requests | Share |
|---|---|---|---|---|
| Aman | Database and migrations | Models, constraints, Alembic migration, seed, DB constraint tests (`backend/app/models`, `backend/alembic`, `backend/scripts`, `backend/tests/test_db_constraints.py`). Also integrated and committed the whole shared codebase: every commit in `main` is his | — (direct commits to `main`) | |
| Anelya | Backend and API tests | Responsible for: FastAPI routers, services and business rules (`backend/app/routers`, `backend/app/services`), API tests (`test_auth.py`, `test_groups.py`, `test_memberships.py`) | — | |
| Arnur | Pages and styles | Built his own frontend version (layout, six HTML pages, mobile-first styles, `render.js` DOM helpers) on branch `feature/frontend-ui`. It was written against a different code base and was not merged into `main` | — | |
| Muhamedzhan | API integration, auth, UI states, README | Responsible for: fetch wrapper and JWT handling (`frontend/js/api.js`, `auth.js`), loading / empty / error states, README | — | |

## AI use statement

This project was developed with substantial help from an AI coding assistant (Claude Code, model Claude Opus 5.5). We gave it the course handbook and our own project requirements. It produced the plan, the API contract, most of the code, the tests and the documentation, working as several role-based agents (architect, database, backend, frontend, tester, security reviewer, examiner). It also ran the tests, a security review and a browser check.

What the team did: roles were split as in the table above. The code in `main` was written and integrated by Aman with the AI assistant; Aman reviewed it, ran it and tested it by hand in the browser.

Aman has read, run and tested the code of the whole request path and can explain it at the defence. No secrets or personal data were shared with the AI tool; all demo data is fictional.
