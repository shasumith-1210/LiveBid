# LiveBid â€” Software Requirements Specification (SRS)

**Version:** 1.1 (implementation-ready revision)
**Status:** Updated to reflect the current repository implementation
**Project:** LiveBid â€” Real-Time Auction & Bidding Platform
**Architecture:** Modular monolith

## 1. Introduction

### 1.1 Purpose
This document defines the functional and non-functional requirements for LiveBid's minimum viable product (MVP). It is the baseline for implementation, testing, deployment, and evaluation.

### 1.2 Product scope
LiveBid is a web application where registered users can create auctions, browse auctions, place bids, receive live updates and outbid notifications, and view completed auction results.

The MVP prioritizes:
- Secure registration and login.
- Correct bidding under concurrent requests.
- Real-time auction updates.
- Persistent bid and notification records.
- Automatic auction closure and winner declaration.
- Local Docker deployment and deployment to a single AWS EC2 instance.

### 1.3 Out of scope
The following are explicitly deferred:
- Payment processing and escrow.
- Payment processing and escrow remain outside the current implementation.
- Microservices, Kubernetes, Kafka, and multi-region deployment.
- Multi-instance high availability and distributed scheduling.

## 2. Users and roles

### 2.1 Registered user
A registered user can:
- Register and log in.
- Create auctions.
- Browse upcoming, active, and completed auctions.
- View auction details and bid history.
- Place bids on other users' active auctions.
- Receive and view outbid notifications.
- View auction results.

An auction creator cannot bid on their own auction.

### 2.2 Administrator
An administrator can access the implemented administrative overview, user listing, auction listing/detail, auction deletion, and user account-status endpoints. These operations are protected by the `admin` role.

## 3. Functional requirements

| ID | Requirement | Acceptance criteria |
|---|---|---|
| FR-01 | User registration | A user can register with a unique email and a password that is stored only as a secure password hash. |
| FR-02 | User login | Valid credentials produce an authenticated session/token; invalid credentials are rejected. |
| FR-03 | Create auction | An authenticated user can create an auction with title, description, starting price, minimum increment, start time, and end time. |
| FR-04 | Browse auctions | Users can retrieve auction listings and filter by status. |
| FR-05 | View auction | Users can retrieve auction details, current highest bid, timing, seller, and status. |
| FR-06 | Place bid | An authenticated user can submit a bid on an eligible auction that they do not own. |
| FR-07 | Validate bid | The server rejects bids below the applicable minimum, bids outside the auction window, and bids on completed auctions. |
| FR-08 | Concurrent bidding | Concurrent requests cannot produce an incorrect highest-bid value or accept a bid below the current required minimum. |
| FR-09 | Live updates | After a bid commits, connected clients in the auction room receive a server-generated `new_bid` event. |
| FR-10 | Outbid notification | When a bidder is outbid, a notification is persisted and then emitted in real time when possible. |
| FR-11 | Countdown | The client displays remaining time using the server-provided end timestamp. |
| FR-12 | Automatic closure | Expired auctions are closed by a background scheduler; bid submission independently rejects bids at or after the end time. |
| FR-13 | Winner declaration | The highest accepted bidder at closure is recorded as winner; an auction with no bids closes without a winner. |
| FR-14 | Bid history | Users can retrieve the accepted bid history for an auction. |
| FR-15 | Notifications | Users can retrieve their persisted notifications. |
| FR-16 | Results | Users can retrieve the result of a completed auction. |

## 4. Non-functional requirements

| ID | Requirement |
|---|---|
| NFR-01 | Bid processing must be transactionally consistent. |
| NFR-02 | Simultaneous bids must not produce an incorrect highest-bid state. |
| NFR-03 | Protected actions require authentication and authorization. |
| NFR-04 | Passwords must never be stored in plain text; use a suitable password-hashing algorithm such as bcrypt. |
| NFR-05 | The application must support concurrent users. |
| NFR-06 | Auction data must persist across application-container restarts. |
| NFR-07 | The application must be deployable locally and on AWS. |
| NFR-08 | Application errors should be logged and observable. |
| NFR-09 | Under a defined test environment and load of 50 simulated concurrent users, the bid API should target p95 response time below 1 second. This is a test target, not a production guarantee. |
| NFR-10 | Concurrent-bidding tests must show no inconsistent highest-bid state or accepted bid below the applicable minimum. |
| NFR-11 | Auction, bid, result, and notification records must remain available after an application-container restart. |
| NFR-12 | Monetary values must use fixed-precision database types, not binary floating-point types. |
| NFR-13 | Application timestamps must be stored and compared in UTC using timezone-aware values. |

## 5. Business constraints

- The first accepted bid must be at least the auction starting price.
- Each subsequent accepted bid must be at least the current highest bid plus the auction's minimum increment.
- The seller cannot bid on their own auction.
- The server/database state is authoritative; client-supplied highest-bid values are never trusted.
- The bid transaction locks the relevant auction row using PostgreSQL `SELECT ... FOR UPDATE`.
- Bid insertion, highest-bid update, and creation of any outbid notification occur in one database transaction.
- WebSocket events are emitted only after a successful commit.
- An auction can have at most one result.
- Auction closure is idempotent.

## 6. System context and technology

| Layer | Technology | Responsibility |
|---|---|---|
| Frontend | React | Browser user interface |
| Reverse proxy | Nginx | Serves frontend and proxies REST/WebSocket traffic |
| Backend | Flask | API endpoints and business logic |
| Real-time | Flask-SocketIO | WebSocket communication and event delivery |
| Database | PostgreSQL | Persistent records and transactional bidding |
| Coordination / rate limiting | Redis | Socket.IO message queue and rate-limit storage |
| Containers | Docker, Docker Compose | Local and cloud runtime consistency |
| CI/CD | GitHub Actions | Build, test, and deployment automation |
| Cloud | AWS EC2 | MVP hosting target |

## 7. External interfaces

### 7.1 User interface
The React application provides registration/login, auction creation, auction listing/detail pages, bidding, countdown display, bid history, notifications, and results.

### 7.2 REST interface
REST APIs handle authentication, auction CRUD operations required by the MVP, bid submission, bid history, results, and notifications. See `API_DESIGN.md`.

### 7.3 WebSocket interface
Flask-SocketIO distributes server-generated live events. Clients may join/leave authorized auction rooms. A client must submit a bid through the authenticated REST endpoint; a client-emitted `new_bid` event must never create or approve a bid.

## 8. Data requirements

The MVP uses these entities:
- `users`
- `auctions`
- `bids`
- `notifications`
- `auction_results`

Required integrity rules include unique user email, foreign keys, positive starting price and increment, end time later than start time, a unique result per auction, and an index on `(auction_id, created_at)` for bid-history retrieval. The `winner_id` on a result is nullable for auctions with no bids.

See `ER_DIAGRAM.md` for the proposed schema.

## 9. Deployment requirements

### 9.1 Local
Docker Compose runs the frontend/Nginx, Flask application, and PostgreSQL. PostgreSQL data is stored in a named persistent volume.

### 9.2 AWS MVP
Deploy to one AWS EC2 instance using Docker Compose:
- Nginx serves the built React app and proxies REST and WebSocket traffic.
- Flask runs the API, business logic, scheduler, and Flask-SocketIO integration.
- PostgreSQL stores persistent application data.
- HTTPS is enabled at the public entry point.
- GitHub Actions runs backend tests and the frontend production build. The current workflow does not deploy to EC2 automatically.
- Production secrets are stored in GitHub Actions secrets or an appropriate AWS secrets mechanism and are never committed.
- PostgreSQL is not exposed publicly.

This is a single-instance MVP deployment, not a highly available production architecture.

## 10. Acceptance and verification

The MVP is ready for evaluation when:
1. Registration and login work.
2. A user can create, browse, and view auctions.
3. Valid bids are accepted and invalid bids are rejected with clear errors.
4. Concurrent bid tests prove the stored highest bid is consistent.
5. Accepted bids are broadcast to connected auction viewers after commit.
6. Outbid notifications are persisted and retrievable even if live delivery is missed.
7. Expired auctions reject bids and close automatically.
8. Results correctly identify the highest accepted bidder or no winner.
9. Bid history and notifications survive application-container restart.
10. Docker Compose works locally and the application is deployed to the EC2 MVP environment.
11. CI runs the relevant automated tests.

## 11. Assumptions and unresolved implementation choices

- Authentication is implemented with JWT access tokens and rotating refresh-token cookies. See `AUTHENTICATION.md` for the implemented lifetime and CSRF behavior.
- The MVP uses one Flask application instance and one scheduler instance.
- Redis is included in the Compose stack and configured for Socket.IO message-queue and rate-limit storage.
- Pagination, rate limiting, email verification, password reset, watchlists, and administrator endpoints are present in the current implementation. Payment processing is not implemented.
- The exact monetary precision/scale and supported currency must be chosen before migrations are finalized.


## 12. Fixed MVP implementation conventions

To keep requirements and implementation consistent:
- An auction's `highest_bid` and `highest_bidder_id` are both `NULL` until its first accepted bid. The API exposes `minimum_next_bid = starting_price` before the first bid.
- A no-bid auction result has `winner = null` and `final_price = null`; the starting price is not treated as a sale price.
- Persisted status transitions are `upcoming` â†’ `active` â†’ `completed`. A single dedicated scheduler process/container activates and closes auctions; the bid endpoint independently enforces start/end timestamps.
- The scheduler runs separately from web workers, using the same backend code and database.
- JWT access tokens expire after 15 minutes. Refresh tokens are persisted as hashes, rotated, and delivered through HttpOnly cookies with a CSRF companion cookie/header. Refresh-token lifetime defaults to 14 days. See `AUTHENTICATION.md`.
- Authentication endpoints have route-specific Flask-Limiter limits; login is configured at 5 requests per 15 minutes using the configured rate-limit storage.
- Bid history is ordered deterministically by `created_at DESC, id DESC`.
- Monetary columns use PostgreSQL `NUMERIC(12,2)`. Auction currency defaults to `INR` in the model.
- Production Flask-SocketIO serving uses a compatible production async worker, not Flask's development server; Nginx forwards WebSocket upgrade headers.
