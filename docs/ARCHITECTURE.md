# LiveBid — System Architecture

**Version:** 1.1 (implementation-ready revision)  
**Architecture style:** Modular monolith  
**Deployment target:** Docker Compose locally; single AWS EC2 instance for MVP

## 1. Architecture overview

LiveBid uses one Flask application organized into modules. The Flask application hosts REST APIs and Flask-SocketIO together. Socket.IO is an extension integrated into the backend process, not a separate backend service.

```mermaid
flowchart TB
    U["Users / Browsers"]
    N["Nginx Reverse Proxy"]
    R["React Frontend"]
    F["Flask Application<br/>REST APIs + Flask-SocketIO"]
    DB[("PostgreSQL")]
    REDIS[("Redis - Optional")]

    U --> N
    N --> R
    N -->|"REST API + WebSocket upgrade"| F
    F --> DB
    F -.->|"Optional future use"| REDIS
    F -.->|"Optional Socket.IO message queue"| REDIS

    GH["GitHub Repository"] --> GA["GitHub Actions"]
    GA --> AWS["AWS EC2"]
```

## 2. Main components

| Component | Responsibility |
|---|---|
| React frontend | Screens, forms, auction countdown, bid history, notifications, and Socket.IO client |
| Nginx | Public entry point; serves React static assets and proxies `/api` and Socket.IO traffic |
| Flask application | Authentication, authorization, auction lifecycle, bid validation, persistence orchestration, and REST APIs |
| Flask-SocketIO | Authorized room membership and server-to-client real-time event delivery |
| PostgreSQL | Source of truth for users, auctions, bids, notifications, and results |
| Redis (optional) | Deferred; may later coordinate Socket.IO broadcasts between multiple backend instances |
| GitHub Actions | Automated checks/build and deployment workflow |
| AWS EC2 | Single-host MVP runtime |

## 3. Modular monolith structure

Suggested backend module boundaries:

```text
backend/
└── app/
    ├── __init__.py
    ├── config.py
    ├── extensions.py
    ├── models/
    ├── auth/
    │   ├── routes.py
    │   └── services.py
    ├── auctions/
    │   ├── routes.py
    │   └── services.py
    ├── bidding/
    │   ├── routes.py
    │   └── services.py
    ├── notifications/
    │   ├── routes.py
    │   └── services.py
    ├── sockets/
    │   ├── events.py
    │   └── rooms.py
    └── jobs/
        └── auction_closer.py
```

Modules share one application process and database, but keep responsibilities separated:
- `auth`: registration, login, token verification.
- `auctions`: creation, listing, details, status transitions.
- `bidding`: transactional bid acceptance and bid history.
- `notifications`: notification persistence and retrieval.
- `sockets`: connection authentication, room authorization, and event emission.
- `jobs`: periodic auction expiry and result creation.

## 4. Request and event flows

### 4.1 Standard REST request

1. Browser sends an HTTPS request to Nginx.
2. Nginx serves static frontend assets or proxies the API request to Flask.
3. Flask authenticates/authorizes the caller where required.
4. The relevant module validates input and applies business rules.
5. Flask reads/writes PostgreSQL.
6. Flask returns a JSON response.

### 4.2 Bid submission

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as Flask
    participant DB as PostgreSQL
    participant S as Flask-SocketIO
    participant V as Auction Viewers

    B->>F: POST /api/auctions/{id}/bids
    F->>DB: BEGIN
    F->>DB: SELECT auction FOR UPDATE
    DB-->>F: Locked current auction row
    F->>F: Authenticate, authorize, validate
    alt Bid rejected
        F->>DB: ROLLBACK
        F-->>B: 4xx error
    else Bid accepted
        F->>DB: INSERT bid
        F->>DB: UPDATE auction highest bid/bidder
        opt Previous highest bidder exists
            F->>DB: INSERT notification
        end
        F->>DB: COMMIT
        F-->>B: 201 accepted
        F->>S: Emit new_bid
        S-->>V: new_bid
        opt Previous highest bidder exists
            F->>S: Emit outbid to user
        end
    end
```

### 4.3 Auction closure

1. A single scheduler instance periodically queries auctions whose end time has passed and which are not completed.
2. The closure service obtains the auction row under a transaction/lock.
3. It rechecks the current status and expiry time.
4. It creates one result using the current highest bidder and highest bid, or a null winner if there were no bids.
5. It marks the auction completed and commits.
6. After commit, it emits `auction_ended` and `winner_declared` as appropriate.

The bid endpoint independently checks the server-side end time. A delayed scheduler must not permit late bids.

## 5. Concurrency and consistency

### 5.1 Why a race condition exists
If two users read the same highest bid concurrently and both validate against that stale value, both requests could be accepted even though one should have been evaluated against the other.

### 5.2 Locking strategy
For a bid:
- Start a database transaction.
- Select the auction row with PostgreSQL `SELECT ... FOR UPDATE`.
- Read the latest committed auction state after obtaining the lock.
- Validate the bid against that state.
- Insert the bid and update `highest_bid` / `highest_bidder_id` in the same transaction.
- Insert an outbid notification in the same transaction if there was a previous highest bidder.
- Commit.
- Emit Socket.IO events only after commit.

Requests targeting the same auction serialize on that auction row. Bids on different auctions can proceed independently.

### 5.3 Transactional event rule
Never emit `new_bid` or `outbid` before the transaction commits. If the transaction rolls back, no client should be told that the bid was accepted.

Persisting notifications in the transaction makes the notification durable even if Socket.IO delivery is interrupted. The client can recover missed notifications through the REST notifications endpoint. Socket.IO delivery itself is best-effort; PostgreSQL remains the source of truth.

## 6. WebSocket design and security

- Authenticate the Socket.IO connection using the chosen authentication token strategy.
- Authorize a user before allowing them to join a private user notification room.
- Authorize auction-room joins according to the product's visibility rules.
- Validate auction identifiers and event payloads.
- Treat all client-originated event data as untrusted.
- Clients may request `join_auction` and `leave_auction`; they must not emit a trusted `new_bid` event.
- Bid creation is only through the authenticated REST endpoint.
- Configure Nginx to support WebSocket upgrade headers and suitable proxy timeouts.

## 7. Auction scheduler

The MVP runs one dedicated scheduler process/container using the same backend image, application configuration, and PostgreSQL database. In Docker Compose, run a separate `scheduler` service with a scheduler command; do not start the scheduler inside Flask web workers. This is a deployment role, not a separate microservice. It periodically activates upcoming auctions and closes expired auctions.

Do not start an independent scheduler in every Flask worker.

Auction closure must be idempotent:
- Recheck status while holding a database lock.
- Enforce a unique constraint on `auction_results.auction_id`.
- Commit the result and completed status together.
- Emit completion events only after commit.

Before scaling to multiple backend instances or scheduler replicas, coordinate job execution or implement a safe database claim/locking strategy.

## 8. Redis decision

Redis is optional and deliberately deferred:
- One Flask-SocketIO instance can serve the MVP.
- PostgreSQL stores all durable business data.
- Add Redis only when multiple backend instances require a shared Socket.IO message queue or a measured caching need exists.
- Redis is not the authoritative store for bids, results, or notifications.

## 9. Deployment architecture

### 9.1 Local

```mermaid
flowchart LR
    Browser["Developer Browser"] --> Nginx["Nginx / React Container"]
    Nginx --> Flask["Flask Container"]
    Flask --> PG[("PostgreSQL Container")]
    PG --> Volume[("Persistent Docker Volume")]
```

Docker Compose runs:
- Frontend/Nginx.
- Flask-SocketIO web application.
- One scheduler process/container (same backend image, separate command).
- PostgreSQL with a persistent volume.
- Optional Redis only when deliberately enabled.

### 9.2 AWS EC2 MVP

```mermaid
flowchart TB
    Internet["Users"] --> HTTPS["HTTPS / Public Entry"]
    HTTPS --> Nginx["Nginx"]
    Nginx --> React["React Static Assets"]
    Nginx --> Flask["Flask + Flask-SocketIO"]
    Flask --> PG[("PostgreSQL Persistent Storage")]
    GH["GitHub"] --> Actions["GitHub Actions"]
    Actions --> EC2["AWS EC2 / Docker Compose"]
```

Production serving:
- Do not use Flask's development server in deployment.
- Run Flask-SocketIO with a compatible production async server/worker. For the MVP, use Gunicorn with the gevent-WebSocket worker (`geventwebsocket.gunicorn.workers.GeventWebSocketWorker`) and a single web worker process; verify the installed `Flask-SocketIO`, `gevent`, and `gevent-websocket` versions together.
- Configure Nginx to forward `/socket.io/` with HTTP/1.1, `Upgrade` and `Connection` headers, and suitable read/send timeouts. Proxy `/api/` to the same Flask application.
- Run the scheduler as a separate Compose service, not as a Gunicorn worker hook.

Deployment controls:
- Single EC2 host for the MVP.
- HTTPS enabled.
- PostgreSQL not publicly exposed.
- Persistent database storage and documented backups.
- Secrets stored in GitHub Actions secrets or an appropriate AWS secrets mechanism.
- `.env`, passwords, private keys, and tokens excluded from Git.
- Restrict inbound security-group rules to required ports.
- GitHub Actions runs tests/build before deployment.

A single EC2 instance is a demonstration/MVP topology, not a highly available production design. A managed database, load balancer, multiple app instances, Redis coordination, and centralized monitoring are future improvements.

## 10. Reliability and observability

Minimum:
- Structured application logs for errors and important lifecycle operations.
- Avoid logging passwords, tokens, or other secrets.
- Health endpoint for application readiness/liveness as appropriate.
- Database backups and restore instructions.
- Automated tests for transaction rollback, simultaneous bids, auction closure, and persistence.
- Monitor application and database errors during deployment.

Prometheus/Grafana may be added as a stretch goal, not a blocker for the MVP.

## 11. Key architecture decisions

| Decision | Rationale |
|---|---|
| Modular monolith | Clear module boundaries without distributed-system overhead |
| One Flask + Flask-SocketIO application | REST and real-time features share application logic and deployment |
| PostgreSQL | Relational integrity and row-level locking support correct bidding |
| `SELECT ... FOR UPDATE` | Serializes bids for the same auction |
| Emit events after commit | Prevents clients seeing rolled-back bids |
| Persist notifications | Allows recovery if live notification delivery fails |
| Redis deferred | Avoids unnecessary infrastructure for a single-instance MVP |
| Single scheduler for MVP | Avoids duplicate jobs in multi-worker deployments |
| Nginx reverse proxy | One public entry point for frontend, REST, and WebSocket traffic |
| Docker Compose + EC2 | Practical local/cloud deployment within MVP scope |
