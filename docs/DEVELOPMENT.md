# Development Guide

## Prerequisites

- Git
- Docker Desktop / Docker Engine with Compose (recommended complete environment)
- Python 3.13 for backend development
- Node.js 22 and npm for frontend development
- PostgreSQL 16 and Redis 7 when running services directly on the host

## Recommended workflow

1. Create a focused feature branch from the current integration branch.
2. Make a small, reviewable change.
3. Add or update backend tests for behavior changes.
4. Run backend tests and the frontend production build.
5. Review the diff for secrets, generated files, and unrelated changes.
6. Open a pull request with purpose, implementation notes, and test evidence.

## Run the full stack

From the repository root:

```bash
cp .env.example .env
# Edit the local environment values
docker compose up -d --build
```

On Windows PowerShell, use `Copy-Item .env.example .env` instead of `cp` if preferred.

## Backend development

From `backend/`, create and activate a Python 3.13 virtual environment, install dependencies, and configure a local `.env` based on `backend/.env.example`:

```bash
python -m venv .venv
pip install -r requirements.txt
flask --app run.py db upgrade
python run.py
```

Start the scheduler separately in another terminal:

```bash
python -m app.scheduler.runner
```

Do not run multiple scheduler instances without implementing scheduler coordination. The scheduler checks for auction lifecycle transitions every five seconds.

## Frontend development

From `frontend/`:

```bash
npm ci
npm run dev
```

Vite serves the frontend on port 5173 by default. Ensure that origin is included in backend `FRONTEND_ORIGINS`. Build with `npm run build`.

## Database migrations

Models are in `backend/app/models/`; migrations are in `backend/migrations/`. After changing a model, create a migration from the backend environment, inspect the generated revision, then apply it:

```bash
flask --app run.py db migrate -m "describe schema change"
flask --app run.py db upgrade
```

Do not edit an already-applied migration casually. Test upgrades against a disposable database and document any data migration or rollback implications.

## Code and data conventions

- Keep auction business rules in backend services, not only in React.
- Use `Decimal` / fixed-precision database types for monetary values.
- Use timezone-aware timestamps and UTC in backend logic.
- Treat client input as untrusted.
- Emit real-time events only after successful database commit.
- Do not commit `.env`, secrets, user data, database dumps, or uploaded user content.
- Update API and business-rule documentation when externally observable behavior changes.

## Git and pull requests

Use descriptive branch names such as `feature/watchlist-filter` or `fix/auction-close-race`. Keep commits scoped and write messages describing the change. A pull request should include a summary, screenshots for visible UI changes, migration notes where applicable, and test results.
