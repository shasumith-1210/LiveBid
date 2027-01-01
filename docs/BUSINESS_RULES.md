# LiveBid — Business Rules

This document summarizes behavior implemented in the current backend. The backend is authoritative; frontend validation is for usability only.

## 1. Accounts and roles

- Registration supports buyer and seller account types. Administrative routes require the `admin` role.
- Passwords are stored as bcrypt hashes.
- Email verification is part of registration. Login rejects unverified accounts.
- Seller-only operations include creating/updating/deleting seller auctions and uploading auction images.
- A seller cannot bid on their own auction.

## 2. Auction creation and lifecycle

- An auction has a title, description, starting price, minimum increment, start/end timestamps, category, currency, and optional image key.
- Prices are stored as PostgreSQL `NUMERIC(12,2)` and validated as positive values with at most two decimal places. The creation route applies an upper bound below 10,000,000,000.
- Currency defaults to `INR` in the model. The API supports category and image-key validation.
- Timestamps must include a timezone and are normalized to UTC.
- If no start time is provided, creation uses the current time; an explicitly provided start time must be in the future. End time must be later than start time.
- The scheduler activates eligible upcoming auctions and completes expired auctions. The bid endpoint independently enforces start/end times.

```mermaid
stateDiagram-v2
    [*] --> upcoming: Created with future start
    [*] --> active: Created to start now
    upcoming --> active: Start time reached
    upcoming --> cancelled: Seller cancels eligible auction
    upcoming --> deleted: Seller removes eligible auction
    active --> completed: End time reached / finalized
    completed --> [*]
    cancelled --> [*]
    deleted --> [*]
```

`deleted` in the diagram represents the listing's deletion marker, not a persisted `status` value. The stored auction status values include `upcoming`, `active`, `completed`, and `cancelled`; deletion is tracked separately by `deleted_at`.

## 3. Bidding

- Only authenticated, verified, active users can place bids.
- A seller cannot bid on their own auction.
- A bid is accepted only while the auction is eligible and within its server-side start/end window.
- The first bid must be at least the starting price.
- Every later bid must be at least `highest_bid + minimum_increment`.
- The backend locks the auction row with PostgreSQL `SELECT ... FOR UPDATE` before validating and updating the bid state. This serializes concurrent bids on the same auction.
- The bid record, auction highest-bid fields, and any outbid notification are committed together.
- Socket.IO events are emitted after commit. A WebSocket event is not a substitute for the REST bid operation.
- Bid history is persisted in PostgreSQL.

## 4. Anti-sniping

The backend supports configurable anti-sniping protection. When a qualifying bid arrives within the configured trigger window before the current end time, the end time can be extended, subject to the configured per-extension and cumulative-extension limits.

| Environment variable | Default | Meaning |
|---|---:|---|
| `ANTI_SNIPE_TRIGGER_SECONDS` | 30 | Near-end window that triggers extension |
| `ANTI_SNIPE_EXTENSION_SECONDS` | 120 | Extension applied to a qualifying bid |
| `ANTI_SNIPE_MAX_TOTAL_EXTENSION_SECONDS` | 600 | Maximum cumulative extension |

## 5. Results and notifications

- Auction finalization records one `AuctionResult` per auction; `auction_id` is unique.
- The winner is the current highest bidder at closure.
- An auction with no accepted bids has a null winner and null final price.
- Finalization is designed to be idempotent and is protected by a row lock and unique result constraint.
- Outbid notifications are persisted as part of bid processing and can be retrieved through the notifications API.

## 6. Seller update, cancellation, and deletion

- Only the owning seller can update, cancel, or delete their auction through seller routes.
- Updates are limited to upcoming auctions and auctions with no bids.
- Cancellation is limited to upcoming auctions with no bids.
- Seller deletion is limited to upcoming auctions with no bids and sets deletion metadata (`deleted_at`, `deleted_by_id`).
- Public auction listing/detail routes exclude auctions marked deleted.
- Administrator deletion is available separately through the admin API. Model fields also track restoration and permanent-deletion metadata; consult the relevant admin route and migrations before relying on any restoration or purge workflow.

## 7. Watchlist and images

- Watchlist membership is unique per user/auction pair through a composite primary key.
- Seller image uploads require authentication and seller role and are rate limited to 30 per hour.
- Uploaded content is subject to the backend's 3 MiB request limit.

## 8. Persistence and integrity

- PostgreSQL is the source of truth.
- Monetary columns use fixed-precision numeric values.
- Timestamps are timezone-aware in the models and application logic uses UTC.
- Foreign keys connect users, auctions, bids, notifications, results, and token records.
- An auction can have at most one result.
