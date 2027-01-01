# LiveBid Frontend

The LiveBid frontend is a React 19 single-page application built with Vite. It communicates with the Flask API and uses the Socket.IO client for real-time auction updates. It is not a local-storage-only demo: account, auction, bid, watchlist, notification, and result data are backed by the API.

## Requirements

- Node.js 22 (the Docker image uses `node:22-alpine`; Node 20.19+ may also work with the installed Vite version)
- npm
- A running LiveBid backend for authenticated and data-backed functionality

## Install and run

From this directory:

```bash
npm ci
npm run dev
```

Open the URL printed by Vite (normally `http://localhost:5173`). The backend must allow this origin in `FRONTEND_ORIGINS`. For a local backend, its API and Socket.IO endpoints should be reachable from the browser.

## Available scripts

| Command | Description |
|---|---|
| `npm run dev` | Start Vite development server on `0.0.0.0` |
| `npm run build` | Create the production bundle in `dist/` |
| `npm run preview` | Preview the built bundle |

## Runtime configuration

`frontend/.env.example` documents the Vite API URL setting. Vite variables exposed to browser code must use the `VITE_` prefix and must never contain secrets. In the Docker build, `VITE_API_URL` is an optional build argument. The supplied Nginx configuration proxies `/api/` and `/socket.io/` to the `backend` service, allowing a same-origin deployment.

## Backend integration

The frontend relies on the Flask API for authentication, auction listings and details, image uploads, bidding, watchlists, notifications, and results. Signed-in users connect to Socket.IO using an access token; the backend validates the token and session before admitting the connection. Guests may still browse public auction data where the API permits it.

For endpoint and event details, see [`../docs/API_DESIGN.md`](../docs/API_DESIGN.md). For cookie and CSRF behavior, see [`../docs/AUTHENTICATION.md`](../docs/AUTHENTICATION.md).

## Build verification

```bash
npm ci
npm run build
```

The GitHub Actions workflow runs this build as part of CI. The frontend package currently defines no separate unit-test script.
