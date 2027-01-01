# Deployment Guide

## 1. Docker Compose deployment

The root `docker-compose.yml` is the reference deployment definition. It builds and starts `postgres`, `redis`, `backend`, `scheduler`, and `web` services. The backend container runs Flask-Migrate upgrade before starting Gunicorn. The scheduler uses the same backend image with `python -m app.scheduler.runner`.

```bash
cp .env.example .env
# Edit secrets, database credentials, URLs and origins
docker compose up -d --build
docker compose ps
docker compose logs -f backend scheduler web
```

The frontend is exposed on `${WEB_PORT:-8080}`. The default local URL is `http://localhost:8080`.

## 2. Required environment values

| Variable | Notes |
|---|---|
| `SECRET_KEY` | Flask application secret; replace sample value |
| `JWT_SECRET_KEY` | JWT signing secret; use a different strong value |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | PostgreSQL initialization credentials |
| `DATABASE_URL` | SQLAlchemy URL; credentials must match PostgreSQL values |
| `REDIS_URL` | Redis connection URL |
| `RATELIMIT_STORAGE_URI` | Rate-limit storage URL; normally Redis |
| `UPLOAD_DIR` | Backend upload directory, mounted to persistent volume in Compose |
| `REFRESH_COOKIE_SECURE` | `false` for local HTTP only; `true` for HTTPS |
| `FRONTEND_ORIGINS` | Exact comma-separated allowed origins; no wildcard |
| `FRONTEND_URL` | Frontend base URL for email links |
| `MAIL_*` | SMTP configuration; needed for real email delivery |
| `WEB_PORT` | Host port for Nginx; defaults to 8080 |
| `ANTI_SNIPE_*` | Anti-sniping trigger, extension, and cumulative cap in seconds |

See `.env.example` for defaults. Never use the placeholder secrets in a hosted environment.

## 3. Health and operations

- `GET /health`: application process check.
- `GET /health/db`: database connectivity check.
- `docker compose ps`: service state and health.
- `docker compose logs -f backend`: API and migration logs.
- `docker compose logs -f scheduler`: auction activation/closure logs.
- `docker compose restart backend scheduler web`: restart application services after configuration/build changes.

Database migrations are run by the backend container command at startup. For manual migration operations, execute Flask-Migrate from the backend container or a configured backend environment; do not install Flask globally on the host merely to operate a containerized app.

## 4. Persistent data and backups

Compose declares named volumes for `postgres_data`, `redis_data`, and `uploads_data`. PostgreSQL and uploaded images are important application data. Back up the database and uploads volume and periodically test restoration. Redis is configured for AOF persistence but is not the authoritative source for bids or auction records.

`docker compose down` preserves named volumes. `docker compose down -v` removes them and can permanently delete local application data.

## 5. AWS EC2 single-host deployment considerations

The repository has previously been used with an EC2-hosted Docker Compose workflow, but this repository's GitHub Actions workflow currently runs CI checks; it does **not** define an automated EC2 deployment job.

For a hosted instance:

1. Provision a supported Ubuntu EC2 instance and install Docker Engine plus the Compose plugin.
2. Restrict the security group to the required public entry point (normally HTTPS) and administrative access from trusted addresses. Do not expose PostgreSQL or Redis publicly.
3. Configure TLS at an appropriate public reverse proxy/load balancer or extend the Nginx deployment to terminate TLS.
4. Set production secrets and exact `FRONTEND_ORIGINS` / `FRONTEND_URL` values in a protected environment file or secrets manager.
5. Set `REFRESH_COOKIE_SECURE=true`.
6. Deploy the repository and run `docker compose up -d --build`.
7. Verify container health, `/health`, `/health/db`, login, uploads, bid updates, and scheduler logs.
8. Configure database and upload backups, log retention, monitoring, and a recovery procedure.

The Compose file currently publishes the Nginx web service on the configured host port (8080 by default). For production, place a TLS-capable public entry point in front of it and avoid exposing an unencrypted public HTTP service.

## 6. Production limitations

This is a single-host MVP topology. It does not provide high availability, managed database failover, automatic infrastructure provisioning, centralized secrets management, or a complete observability/backup platform. Before production use, perform a security review, load testing, backup/restore testing, and operational hardening.
