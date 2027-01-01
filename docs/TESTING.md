# Testing and Continuous Integration

## Backend tests

Run from `backend/` with dependencies installed:

```bash
python -m pytest -q
```

The test suite is under `backend/tests/` and covers authentication, sessions, auctions, bidding, notifications, scheduler behavior, market functionality, email verification, password reset, and administration.

Some tests require PostgreSQL, including the concurrency test. Configure `TEST_DATABASE_URL` to a dedicated disposable test database. The test setup can create and drop tables; never point it at a production or valuable development database.

Example (adjust credentials and host for your local PostgreSQL instance):

```powershell
$env:TEST_DATABASE_URL = "postgresql+psycopg://postgres:postgres@localhost:5432/livebid_test"
python -m pytest -q
```

## Frontend build

Run from `frontend/`:

```bash
npm ci
npm run build
```

The current frontend `package.json` defines `dev`, `build`, and `preview` scripts; it does not define a separate frontend unit-test script.

## Docker verification

From the repository root:

```bash
docker compose up -d --build
docker compose ps
docker compose logs --tail=100 backend scheduler web
```

Check `http://localhost:8080`, `/health`, and `/health/db` through the backend route/proxy as configured.

## GitHub Actions

`.github/workflows/ci.yml` defines two jobs:

1. **Backend Tests** — Ubuntu runner, PostgreSQL 16 service, Python 3.13, installs `backend/requirements.txt`, and runs `python -m pytest -v` from `backend/`.
2. **Frontend Build** — Ubuntu runner, Node.js 22, `npm ci`, and `npm run build` from `frontend/`.

The workflow runs on pushes to branches and pull requests. It is a CI workflow; no deployment job is defined in this file.

## Before opening a pull request

- Run the backend tests relevant to the change (preferably the full suite).
- Run the frontend production build when frontend code or dependencies change.
- Test migrations against a disposable database.
- For bid or scheduler changes, include concurrency/lifecycle test evidence.
- For API changes, update `docs/API_DESIGN.md` and relevant frontend integration notes.
