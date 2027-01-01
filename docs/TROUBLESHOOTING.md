# Troubleshooting

## Docker commands fail or services are unhealthy

```bash
docker compose ps
docker compose logs --tail=100 backend
docker compose logs --tail=100 postgres
docker compose logs --tail=100 redis
docker compose logs --tail=100 scheduler
```

Confirm Docker Desktop / Docker Engine is running, required ports are available, and `.env` exists at the repository root.

## Backend reports missing secrets

The Flask app requires both `SECRET_KEY` and `JWT_SECRET_KEY`. Copy `.env.example` to `.env` and replace the sample values. Do not use sample secrets outside local development.

## Database connection or migration errors

- Confirm `postgres` is healthy: `docker compose ps`.
- Ensure `DATABASE_URL` host is `postgres` when running inside Compose.
- Ensure the database name, username, and password match `POSTGRES_DB`, `POSTGRES_USER`, and `POSTGRES_PASSWORD`.
- Inspect `docker compose logs backend` for migration errors.
- For host-run backend development, use a host-reachable PostgreSQL hostname rather than the Compose service DNS name.

## Frontend cannot reach the API

- In Compose, open the site through the Nginx service (default `http://localhost:8080`) so `/api/` is proxied to the backend.
- In Vite development, make sure the backend allows the Vite origin in `FRONTEND_ORIGINS`.
- Check `FRONTEND_URL` and any `VITE_API_URL` value for the environment being used.
- Do not set `FRONTEND_ORIGINS=*`; the backend rejects wildcard origins.

## Login, refresh, or session problems

- Confirm the account email is verified and the account is active.
- Ensure browser cookies are enabled.
- Local HTTP uses `REFRESH_COOKIE_SECURE=false` in the sample configuration. HTTPS deployments should use `true`.
- Refresh/logout requests must include the expected CSRF header value. See `docs/AUTHENTICATION.md`.
- Check browser origin and cookie path behavior if frontend and API are hosted on different origins.

## Email is not delivered

Configure the `MAIL_SERVER`, `MAIL_PORT`, `MAIL_USE_TLS`, `MAIL_USERNAME`, `MAIL_PASSWORD`, and `MAIL_DEFAULT_SENDER` variables. For local tests, mail suppression may be enabled. Check backend logs and SMTP provider settings; never paste SMTP credentials into issue reports.

## Socket.IO does not connect or live updates are missing

- Confirm the backend is healthy and Redis is healthy.
- Check `FRONTEND_ORIGINS` includes the exact browser origin.
- Confirm Nginx proxies `/socket.io/` with HTTP/1.1 upgrade headers.
- Check the browser console and backend logs for handshake/authentication errors.
- An access token must be valid and associated with a live refresh-token session.

## Auction does not automatically start or close

- Check `docker compose logs -f scheduler`.
- Confirm the scheduler container is running and can connect to PostgreSQL.
- Ensure only one scheduler instance is running unless coordination has been added.
- The bid endpoint enforces start/end times independently; scheduler delay should not allow bids after end time.

## Uploaded images are missing

- Confirm the `uploads_data` volume is mounted at `/app/uploads` for the backend.
- Check `UPLOAD_DIR` and backend permissions.
- Check Nginx/backend logs and ensure the upload is within the 3 MiB request limit.

## Resetting local data

`docker compose down -v` removes named volumes, including PostgreSQL and uploaded files. This is destructive. Back up anything needed before running it.
