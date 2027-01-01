# LiveBid â€” System Architecture

**Architecture style:** Modular monolith with a separate scheduler process
**Runtime:** Docker Compose; single-host deployment can use the same service layout

## 1. Overview

The React single-page application is served by Nginx. Nginx serves static frontend files and proxies `/api/` and `/socket.io/` requests to one Flask application. Flask-SocketIO is integrated into that backend process. PostgreSQL stores application records. Redis is configured as the Socket.IO message queue and rate-limit storage. A separate scheduler container runs the same backend image and periodically activates and finalizes auctions.

```mermaid
flowchart TB
    B[Browser] --> N[Nginx]
    N -->|Static files| R[React application]
    N -->|REST and Socket.IO| F[Flask application]
    F --> DB[(PostgreSQL)]
    F <--> REDIS[(Redis)]
    SCH[Scheduler process] --> DB
    SCH -->|Post-commit events| REDIS
```

## 2. Runtime services

| Service | Responsibility |
|---|---|
| `web` | Nginx; serves the Vite build and proxies API and Socket.IO traffic |
| `backend` | Flask REST API, JWT authentication, business services, and Flask-SocketIO |
| `scheduler` | Runs `python -m app.scheduler.runner`; checks auctions every five seconds |
| `postgres` | Persistent relational database |
| `redis` | Socket.IO message queue and rate-limit storage configured by the backend |

The Compose file defines named volumes for PostgreSQL, Redis, and uploaded files. The scheduler is a separate process, not a separate microservice with its own database.

## 3. Backend modules

- `auth/`: registration, email verification, login, refresh/logout, password changes and resets, session helpers, and role decorators.
- `auctions/`: creation, listing, detail, update, cancellation, deletion, serialization, and result access.
- `bidding/`: bid endpoint and transaction/business service.
- `notifications/`: notification retrieval, read state, and deletion.
- `admin/`: administrator overview and management endpoints.
- `sockets/`: JWT-authenticated Socket.IO connection and auction-room joining.
- `scheduler/`: periodic auction activation/finalization and completion broadcasts.
- `models/`: SQLAlchemy models for users, auctions, bids, results, notifications, watchlists, and authentication tokens.
- `uploads.py`: seller image upload and public image retrieval.

## 4. Bid processing

```mermaid
sequenceDiagram
    participant C as Client
    participant API as Flask API
    participant DB as PostgreSQL
    participant WS as Socket.IO
    participant V as Auction viewers
    C->>API: POST /api/auctions/{id}/bids
    API->>DB: Lock auction row (SELECT FOR UPDATE)
    API->>API: Validate session, bidder, timing and amount
    alt Invalid bid
      API->>DB: Roll back
      API-->>C: Error response
    else Valid bid
      API->>DB: Insert bid and update auction highest bid
      API->>DB: Persist outbid notification when applicable
      API->>DB: Commit
      API-->>C: Accepted bid response
      API->>WS: Emit committed bid events
      WS-->>V: new_bid / outbid updates
    end
```

The auction row lock serializes bids for one auction. The database transaction writes the bid, updates the auction's current highest bid and bidder, and persists an outbid notification where applicable. Events are emitted after commit; clients must not treat client-originated events as authoritative bids.

## 5. Auction scheduler

The scheduler loop calls the auction processing service every five seconds. It activates eligible upcoming auctions and finalizes expired auctions. Finalization is protected by a row lock and a unique result-per-auction constraint. The bid service independently checks auction timing, so a delayed scheduler does not make an expired auction bid-eligible. Run one scheduler instance unless scheduler coordination is deliberately added.

## 6. Redis and persistence

PostgreSQL is the authoritative store for users, auctions, bids, notifications, results, and tokens. Redis is configured in `create_app()` as the Socket.IO `message_queue` outside tests; `RATELIMIT_STORAGE_URI` configures Flask-Limiter storage. Redis is not the authoritative store for auction state or bids.

## 7. Deployment

The Compose stack builds the frontend into an Nginx image, runs the backend under Gunicorn with the `gthread` worker, and runs the scheduler separately. Nginx forwards WebSocket upgrade headers to `/socket.io/`. The repository's Compose configuration does not itself provision TLS certificates, cloud infrastructure, backups, or monitoring; these must be supplied by the deployment environment. See [Deployment](DEPLOYMENT.md).
