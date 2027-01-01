# LiveBid — Real-Time Auction Marketplace

LiveBid is a full-stack auction marketplace. Buyers can discover auctions and place bids; sellers can create and manage listings; administrators have dedicated management endpoints. Accepted bids are persisted by the Flask API and broadcast to connected auction viewers through Socket.IO.

> **Project status:** This repository contains an actively developed MVP. Payment processing is not implemented. Review the deployment and security notes before exposing an instance to the public internet.

<p align="center">
  <img alt="React" src="https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black" />
  <img alt="Vite" src="https://img.shields.io/badge/Vite-6-646CFF?logo=vite&logoColor=white" />
  <img alt="Python" src="https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white" />
  <img alt="Flask" src="https://img.shields.io/badge/Flask-3-black?logo=flask" />
  <img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white" />
  <img alt="Docker" src="https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white" />
</p>

## Features

- Buyer and seller registration, login, email verification, password reset, and session refresh.
- Seller auction creation, editing of eligible upcoming auctions, cancellation, and deletion of eligible listings.
- Auction discovery with status, category, search, sorting, and pagination options.
- Transactional bidding with server-side validation and row-level locking.
- Live auction updates and user notifications through Flask-SocketIO.
- Auction watchlists, bid history, seller auction lists, and auction results.
- Configurable anti-sniping extensions.
- Administrator overview, user and auction management, and account status controls.
- Docker Compose environment with PostgreSQL, Redis, Flask backend, a separate scheduler, and Nginx-served React frontend.

## Technology

| Area | Implementation |
|---|---|
| Frontend | React 19, Vite 6, React Router, Socket.IO client |
| Backend | Python 3.13, Flask, Flask-SQLAlchemy, Flask-Migrate |
| Authentication | Flask-JWT-Extended, bcrypt, refresh-token cookies and CSRF checks |
| Database | PostgreSQL 16; SQLAlchemy models and Alembic migrations |
| Real-time | Flask-SocketIO |
| Supporting service | Redis (Socket.IO message queue and rate-limit storage configuration) |
| Web serving | Nginx |
| Runtime | Docker and Docker Compose |
| CI | GitHub Actions (backend tests and frontend build) |

## Architecture

```mermaid
flowchart TD
    U["User Browser"] --> N["Nginx Reverse Proxy"]

    N -->|"Static files"| R["React Frontend"]
    N -->|"/api and /socket.io"| F["Flask Backend API"]

    R <-->|"Socket.IO Client"| F

    F --> P[("PostgreSQL Database")]
    F <-->|"Message Queue"| C[("Redis")]

    S["Auction Scheduler"] --> P
    S --> F
```

The backend is a modular monolith. The scheduler is a separate process using the same backend code and database; it periodically activates and finalizes auctions. PostgreSQL is the source of truth for auction and bid data. Redis supports cross-process Socket.IO coordination and rate-limit storage; it is not the authoritative bid store.

## Quick start with Docker

### Prerequisites

- Git
- Docker Desktop (Windows/macOS) or Docker Engine with the Compose plugin (Linux)

### 1. Clone

```bash
git clone https://github.com/shasumith-1210/LiveBid.git
cd LiveBid
```

### 2. Create environment file

PowerShell:

```powershell
Copy-Item .env.example .env
```

macOS/Linux:

```bash
cp .env.example .env
```

Edit `.env`. At minimum, replace `SECRET_KEY`, `JWT_SECRET_KEY`, and `POSTGRES_PASSWORD`. Make sure the password in `DATABASE_URL` matches `POSTGRES_PASSWORD`. Keep `.env` private and never commit real credentials.

For a local HTTP setup, the example uses `REFRESH_COOKIE_SECURE=false`. Set it to `true` when serving the application over HTTPS.

### 3. Build and start

```bash
docker compose up -d --build
```

The Compose stack contains:

| Service | Purpose |
|---|---|
| `web` | Nginx serves the built frontend and proxies API / Socket.IO requests; host port defaults to `8080` |
| `backend` | Flask API, migrations at container startup, and Socket.IO |
| `scheduler` | Activates upcoming auctions and closes expired auctions |
| `postgres` | Persistent application database |
| `redis` | Socket.IO message queue and rate-limit storage |

Open **http://localhost:8080**.

### 4. Check services and logs

```bash
docker compose ps
docker compose logs -f backend
docker compose logs -f scheduler
docker compose logs -f web
```

Health endpoints (through the backend container) are `/health` and `/health/db`.

### 5. Stop

```bash
docker compose down
```

Named volumes preserve PostgreSQL, Redis, and uploaded-image data. **Do not use `docker compose down -v` unless you intentionally want to remove those volumes and their data.**

## Local development without Docker

The Docker workflow is the recommended path because it provides the complete service set. For separate frontend/backend development, run PostgreSQL and Redis separately, configure `backend/.env` using `backend/.env.example`, and ensure the configured database and Redis URLs are reachable from the host.

Backend (from `backend/`):

```bash
python -m venv .venv
# Activate the virtual environment, then:
pip install -r requirements.txt
flask --app run.py db upgrade
python run.py
```

In a second backend terminal, start the auction scheduler:

```bash
python -m app.scheduler.runner
```

Frontend (from `frontend/`):

```bash
npm ci
npm run dev
```

Vite normally serves the development app at **http://localhost:5173**. Configure `FRONTEND_ORIGINS` and `FRONTEND_URL` to match the frontend origin. See [Development](docs/DEVELOPMENT.md) for more detail.

## Testing

Backend tests (from `backend/`):

```bash
python -m pytest -q
```

Some database/concurrency tests require a disposable PostgreSQL database. Set `TEST_DATABASE_URL` to a dedicated test database before running the suite; tests may create/drop test tables. Never point it at production data.

Frontend production build (from `frontend/`):

```bash
npm ci
npm run build
```

GitHub Actions runs backend tests against PostgreSQL 16 and builds the frontend on pushes and pull requests. See [Testing and CI](docs/TESTING.md).

## Documentation

| Document | Description |
|---|---|
| [Documentation index](docs/README.md) | Guide to all project documentation |
| [Architecture](docs/ARCHITECTURE.md) | Runtime components, flows, and deployment topology |
| [API reference](docs/API_DESIGN.md) | Implemented route inventory and Socket.IO events |
| [Business rules](docs/BUSINESS_RULES.md) | Auction, bidding, roles, deletion, and anti-sniping rules |
| [ER diagram](docs/ER_DIAGRAM.md) | Database entities and relationships |
| [Authentication](docs/AUTHENTICATION.md) | Access tokens, refresh cookies, CSRF, verification, and reset flows |
| [Deployment](docs/DEPLOYMENT.md) | Compose and AWS-hosting operational guidance |
| [Development](docs/DEVELOPMENT.md) | Local setup, environment, and contribution workflow |
| [Testing and CI](docs/TESTING.md) | Test commands and CI pipeline |
| [Troubleshooting](docs/TROUBLESHOOTING.md) | Common setup and runtime problems |
| [Requirements](docs/SRS.md) | Software requirements specification |

## Repository layout

```text
LiveBid/
├── .github/workflows/ci.yml
├── backend/
│   ├── app/                 # Flask modules, models, scheduler, sockets
│   ├── migrations/          # Alembic / Flask-Migrate revisions
│   ├── tests/               # Backend automated tests
│   ├── Dockerfile
│   └── requirements.txt
├── docs/                    # Technical and operational documentation
├── frontend/
│   ├── src/                 # React application
│   ├── public/              # Static assets
│   └── package.json
├── nginx/nginx.conf
├── docker-compose.yml
└── .env.example
```

## Current scope and planned work

Implemented functionality is described above and in the detailed documents. The repository does not currently implement payment capture or settlement. Potential future work includes payment-provider integration, expanded analytics, stronger production observability, and high-availability deployment. Treat these as future work rather than existing capabilities.

## Security notes

- Use unique, high-entropy secrets outside local development.
- Serve production traffic over HTTPS and set `REFRESH_COOKIE_SECURE=true`.
- Restrict `FRONTEND_ORIGINS` to exact trusted origins; wildcard origins are rejected by app startup.
- Keep PostgreSQL and Redis off the public internet.
- Back up PostgreSQL and the uploads volume; test restore procedures.
- Do not commit `.env`, SMTP credentials, tokens, private keys, or database dumps.
- The included Compose topology is a single-host MVP arrangement, not a highly available or independently security-audited production platform.

## Contributing

Use a focused branch for each change, add or update tests for behavior changes, run the backend test suite and frontend build, and open a pull request with a clear description. See [Development](docs/DEVELOPMENT.md).

---

<p align="center"><strong>LiveBid — Every Bid Counts.</strong></p>
