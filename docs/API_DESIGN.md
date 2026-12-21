# LiveBid — API Design

**Version:** 1.1 (implementation-ready revision)  
**Base path:** `/api`  
**Format:** JSON over HTTPS  
**Real-time transport:** Socket.IO / WebSocket via Flask-SocketIO

## 1. Conventions

### 1.1 Authentication
Protected endpoints require a JWT access token. MVP policy: access token expires after 30 minutes; refresh tokens are deferred, so users log in again after expiry. The frontend keeps the token in memory (not localStorage) and sends it as a Bearer token. Socket.IO authenticates the connection using the same token. Apply login rate limiting (initial target: 5 failed attempts per account/IP per 15 minutes) and return a generic authentication error.

Example header:

```http
Authorization: Bearer <access_token>
Content-Type: application/json
```

Never put passwords or tokens in URLs or logs.

### 1.2 Common response shape

Success:

```json
{
  "data": {},
  "message": "Request completed"
}
```

Error:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "The submitted bid is below the minimum required amount"
  }
}
```

Use appropriate HTTP status codes:
- `200 OK`: successful read/update.
- `201 Created`: resource created.
- `400 Bad Request`: malformed or invalid request.
- `401 Unauthorized`: missing/invalid authentication.
- `403 Forbidden`: authenticated but not permitted.
- `404 Not Found`: resource does not exist.
- `409 Conflict`: state conflict, such as auction no longer accepting bids.
- `422 Unprocessable Entity`: well-formed input that fails business validation, if this convention is adopted consistently.
- `500 Internal Server Error`: unexpected server failure.

## 2. REST endpoint summary

| Method | Endpoint | Auth | Purpose |
|---|---|---|---|
| POST | `/api/auth/register` | No | Register user |
| POST | `/api/auth/login` | No | Authenticate user |
| GET | `/api/auctions` | No | List/browse auctions |
| POST | `/api/auctions` | Yes | Create auction |
| GET | `/api/auctions/{auction_id}` | No | Get auction details |
| POST | `/api/auctions/{auction_id}/bids` | Yes | Submit a bid |
| GET | `/api/auctions/{auction_id}/bids` | No | Get accepted bid history |
| GET | `/api/auctions/{auction_id}/result` | No | Get auction result |
| GET | `/api/notifications` | Yes | Get current user's notifications |
| PATCH | `/api/notifications/{notification_id}` | Yes | Mark own notification as read |

The PATCH notification endpoint is included as a practical MVP interface for the `is_read` field.

## 3. Endpoint contracts

### 3.1 Register

`POST /api/auth/register`

Request:

```json
{
  "username": "sam",
  "email": "sam@example.com",
  "password": "use-a-strong-password"
}
```

Success `201`:

```json
{
  "data": {
    "id": 42,
    "username": "sam",
    "email": "sam@example.com"
  },
  "message": "Account created"
}
```

Rules:
- Email must be unique.
- Validate required fields and password policy.
- Hash the password before storing it.
- Never return `password_hash`.

### 3.2 Login

`POST /api/auth/login`

Request:

```json
{
  "email": "sam@example.com",
  "password": "use-a-strong-password"
}
```

Success `200` (illustrative JWT response):

```json
{
  "data": {
    "access_token": "<token>",
    "token_type": "Bearer",
    "user": {
      "id": 42,
      "username": "sam"
    }
  }
}
```

Rules:
- Use a generic authentication error for invalid email/password combinations.
- Do not reveal whether a particular email is registered.
- Do not log credentials or token values.

### 3.3 List auctions

`GET /api/auctions?status=active&page=1&limit=20`

Optional query parameters:
- `status`: `upcoming`, `active`, or `completed`.
- `page`: one-based page number.
- `limit`: page size with a server-enforced maximum.

Success `200`:

```json
{
  "data": [
    {
      "id": 101,
      "title": "Vintage Camera",
      "starting_price": "100.00",
      "highest_bid": "150.00",
      "minimum_next_bid": "160.00",
      "min_increment": "10.00",
      "start_time": "2026-12-20T10:00:00Z",
      "end_time": "2026-12-25T10:00:00Z",
      "status": "active"
    }
  ],
  "pagination": {
    "page": 1,
    "limit": 20,
    "total": 1
  }
}
```

Return monetary values as decimal strings (or another consistent exact-decimal representation), not JSON floating-point numbers.

### 3.4 Create auction

`POST /api/auctions`

Authentication required.

Request:

```json
{
  "title": "Vintage Camera",
  "description": "A camera in good working condition",
  "starting_price": "100.00",
  "min_increment": "10.00",
  "start_time": "2026-12-20T10:00:00Z",
  "end_time": "2026-12-25T10:00:00Z"
}
```

Success `201`:

```json
{
  "data": {
    "id": 101,
    "seller_id": 42,
    "title": "Vintage Camera",
    "starting_price": "100.00",
    "highest_bid": null,
    "highest_bidder_id": null,
    "status": "upcoming"
  },
  "message": "Auction created"
}
```

Rules:
- Seller is taken from the authenticated identity, not the request body.
- Starting price and increment must be positive.
- End time must be later than start time.
- Use UTC timestamps.
- Reject unknown/unsupported status fields supplied by clients.

### 3.5 Get auction details

`GET /api/auctions/{auction_id}`

Success `200`:

```json
{
  "data": {
    "id": 101,
    "seller": {
      "id": 42,
      "username": "sam"
    },
    "title": "Vintage Camera",
    "description": "A camera in good working condition",
    "starting_price": "100.00",
    "highest_bid": "150.00",
    "minimum_next_bid": "160.00",
    "highest_bidder_id": 57,
    "min_increment": "10.00",
    "start_time": "2026-12-20T10:00:00Z",
    "end_time": "2026-12-25T10:00:00Z",
    "status": "active"
  }
}
```

### 3.6 Place bid

`POST /api/auctions/{auction_id}/bids`

Authentication required.

Request:

```json
{
  "amount": "160.00"
}
```

Success `201`:

```json
{
  "data": {
    "bid_id": 9001,
    "auction_id": 101,
    "bidder_id": 73,
    "amount": "160.00",
    "created_at": "2026-12-21T11:22:33Z",
    "highest_bid": "160.00"
  },
  "message": "Bid accepted"
}
```

Validation:
- User must be authenticated.
- Seller cannot bid on their own auction.
- Auction must have started and current server time must be before `end_time`.
- Auction must not be completed.
- First bid must be at least `starting_price`.
- Subsequent bid must be at least `current_highest_bid + min_increment`.
- Amount must be a valid positive decimal.
- Client-supplied highest bid, bidder identity, auction status, and timestamps are ignored.

Concurrency:
- Begin a PostgreSQL transaction.
- Lock the auction row using `SELECT ... FOR UPDATE`.
- Read the latest state and validate under the lock.
- Insert bid, update auction high-bid fields, and insert any outbid notification in the same transaction.
- Commit.
- Emit real-time events only after commit.

Potential errors:
- `401`: authentication required.
- `403`: seller attempted to bid.
- `404`: auction not found.
- `409`: auction is not accepting bids / has ended.
- `422`: amount below minimum or invalid monetary value.

### 3.7 Bid history

`GET /api/auctions/{auction_id}/bids?page=1&limit=20`

Success `200`:

```json
{
  "data": [
    {
      "id": 9001,
      "bidder": {
        "id": 73,
        "username": "alex"
      },
      "amount": "160.00",
      "created_at": "2026-12-21T11:22:33Z"
    }
  ],
  "pagination": {
    "page": 1,
    "limit": 20,
    "total": 1
  }
}
```

Return accepted bids only, newest first, with deterministic ordering: `ORDER BY created_at DESC, id DESC`. Apply pagination.

### 3.8 Auction result

`GET /api/auctions/{auction_id}/result`

Success `200` when a result exists:

```json
{
  "data": {
    "auction_id": 101,
    "winner": {
      "id": 73,
      "username": "alex"
    },
    "final_price": "160.00",
    "closed_at": "2026-12-25T10:00:01Z"
  }
}
```

For an auction with no bids, `winner` is `null`. For a no-bid auction, return `"winner": null` and `"final_price": null`. Do not use the starting price as a final sale price. If the auction has not closed, return `409 RESULT_NOT_AVAILABLE`.

### 3.9 Notifications

`GET /api/notifications?page=1&limit=20`

Authentication required. Return only the current user's notifications, newest first.

Example:

```json
{
  "data": [
    {
      "id": 501,
      "auction_id": 101,
      "type": "outbid",
      "message": "You have been outbid on Vintage Camera",
      "is_read": false,
      "created_at": "2026-12-21T11:22:33Z"
    }
  ],
  "pagination": {
    "page": 1,
    "limit": 20,
    "total": 1
  }
}
```

`PATCH /api/notifications/{notification_id}`

Request:

```json
{
  "is_read": true
}
```

Only the notification owner may update it. Do not allow clients to change `user_id`, `auction_id`, `type`, or message.

## 4. WebSocket / Socket.IO contract

### 4.1 Connection
Connect to the Flask-SocketIO endpoint through Nginx. Authenticate the connection using the chosen token mechanism (for example, an auth payload during Socket.IO connection).

### 4.2 Client-to-server events

| Event | Payload | Behavior |
|---|---|---|
| `join_auction` | `{ "auction_id": 101 }` | Validate auction and authorize room membership |
| `leave_auction` | `{ "auction_id": 101 }` | Leave the specified room |
| `mark_notification_read` | `{ "notification_id": 501 }` | Optional; if implemented, enforce notification ownership; REST PATCH remains the documented API |

Do not implement a client-to-server `new_bid` event as a bid submission mechanism. Bids go through REST.

### 4.3 Server-to-client events

#### `new_bid`
Broadcast to the authorized auction room after the bid transaction commits.

```json
{
  "auction_id": 101,
  "bid_id": 9001,
  "amount": "160.00",
  "highest_bid": "160.00",
  "bidder": {
    "id": 73,
    "username": "alex"
  },
  "created_at": "2026-12-21T11:22:33Z"
}
```

#### `outbid`
Emit to the previous highest bidder's authenticated private user room after commit.

```json
{
  "auction_id": 101,
  "notification_id": 501,
  "type": "outbid",
  "message": "You have been outbid on Vintage Camera"
}
```

#### `auction_ended`
Broadcast to the auction room after closure commits.

```json
{
  "auction_id": 101,
  "status": "completed",
  "closed_at": "2026-12-25T10:00:01Z"
}
```

#### `winner_declared`
Broadcast after closure commits. For no-bid auctions, `winner` is null.

```json
{
  "auction_id": 101,
  "winner": {
    "id": 73,
    "username": "alex"
  },
  "final_price": "160.00"
}
```

## 5. Room naming and authorization

Suggested room names:
- Auction room: `auction:<auction_id>`
- User room: `user:<user_id>`

The server, not the client, determines the authenticated user ID. Never let a client join another user's private notification room by supplying an arbitrary user ID. Validate auction-room access before joining.

## 6. Delivery and consistency guarantees

- PostgreSQL is the source of truth.
- A successful REST bid response means the transaction committed.
- Emit `new_bid` and `outbid` only after commit.
- Socket.IO delivery is best-effort; clients should refresh auction state and notifications through REST after reconnecting.
- Persist notifications before attempting live delivery.
- Consider an idempotency key for bid requests if duplicate client retries become a practical issue; it is a possible enhancement, not a prerequisite for the first implementation.
