# LiveBid — Entity Relationship Diagram and Database Schema

**Version:** 1.1 (implementation-ready revision)  
**Database:** PostgreSQL

## 1. Entity relationship diagram

```mermaid
erDiagram
    USERS ||--o{ AUCTIONS : creates
    USERS ||--o{ BIDS : places
    USERS ||--o{ NOTIFICATIONS : receives
    USERS o|--o{ AUCTIONS : "is highest bidder"
    AUCTIONS ||--o{ BIDS : contains
    AUCTIONS ||--o{ NOTIFICATIONS : relates_to
    AUCTIONS ||--o| AUCTION_RESULTS : produces
    USERS o|--o{ AUCTION_RESULTS : wins

    USERS {
        bigint id PK
        varchar username
        varchar email UK
        varchar password_hash
        varchar role
        timestamptz created_at
    }

    AUCTIONS {
        bigint id PK
        bigint seller_id FK
        bigint highest_bidder_id FK
        varchar title
        text description
        numeric starting_price
        numeric highest_bid
        numeric min_increment
        timestamptz start_time
        timestamptz end_time
        varchar status
        timestamptz created_at
    }

    BIDS {
        bigint id PK
        bigint auction_id FK
        bigint bidder_id FK
        numeric amount
        timestamptz created_at
    }

    NOTIFICATIONS {
        bigint id PK
        bigint user_id FK
        bigint auction_id FK
        varchar type
        text message
        boolean is_read
        timestamptz created_at
    }

    AUCTION_RESULTS {
        bigint id PK
        bigint auction_id FK_UK
        bigint winner_id FK
        numeric final_price
        timestamptz closed_at
    }
```

## 2. Tables and columns

The following is a logical schema. Exact naming, ID type, monetary precision/scale, and migration conventions should be finalized before implementation.

### 2.1 `users`

| Column | Suggested type | Constraints | Purpose |
|---|---|---|---|
| `id` | BIGINT generated identity | PK | User identifier |
| `username` | VARCHAR(80) | NOT NULL | Display name |
| `email` | VARCHAR(255) | NOT NULL, UNIQUE | Login identity |
| `password_hash` | VARCHAR(255) | NOT NULL | Password hash; never store plaintext |
| `role` | VARCHAR(30) | NOT NULL, default `user` | Future role-based administration |
| `created_at` | TIMESTAMPTZ | NOT NULL, default current timestamp | Account creation time |

### 2.2 `auctions`

| Column | Suggested type | Constraints | Purpose |
|---|---|---|---|
| `id` | BIGINT generated identity | PK | Auction identifier |
| `seller_id` | BIGINT | FK → users.id, NOT NULL | Auction creator |
| `highest_bidder_id` | BIGINT | FK → users.id, NULL allowed | Current highest bidder |
| `title` | VARCHAR(200) | NOT NULL | Auction title |
| `description` | TEXT | NOT NULL | Auction description |
| `starting_price` | NUMERIC(12,2) | NOT NULL, CHECK > 0 | Opening minimum |
| `highest_bid` | NUMERIC(12,2) | NULL allowed | Highest accepted bid; `NULL` until the first accepted bid |
| `min_increment` | NUMERIC(12,2) | NOT NULL, CHECK > 0 | Required increase after first bid |
| `start_time` | TIMESTAMPTZ | NOT NULL | Auction start |
| `end_time` | TIMESTAMPTZ | NOT NULL | Auction end |
| `status` | VARCHAR(20) | NOT NULL | `upcoming`, `active`, `completed` |
| `created_at` | TIMESTAMPTZ | NOT NULL, default current timestamp | Creation time |

**Important modeling note:** The product rule distinguishes an auction with no accepted bids from one with a bid. **MVP convention (use consistently):** `highest_bid` and `highest_bidder_id` are both `NULL` until the first accepted bid. The API may expose a separately calculated `minimum_next_bid` equal to `starting_price` when there are no bids. After the first bid, `highest_bid` stores the accepted amount. The first bid must be ≥ starting price; later bids must be ≥ highest accepted bid + increment.

### 2.3 `bids`

| Column | Suggested type | Constraints | Purpose |
|---|---|---|---|
| `id` | BIGINT generated identity | PK | Bid identifier |
| `auction_id` | BIGINT | FK → auctions.id, NOT NULL | Target auction |
| `bidder_id` | BIGINT | FK → users.id, NOT NULL | Bidder |
| `amount` | NUMERIC(12,2) | NOT NULL, CHECK > 0 | Accepted bid amount |
| `created_at` | TIMESTAMPTZ | NOT NULL, default current timestamp | Server-side acceptance time |

Only accepted bids are inserted. Rejected attempts should not appear in the accepted bid history. Add an index on `(auction_id, created_at)`; optionally add `(bidder_id, created_at)` if user bid-history queries are implemented.

### 2.4 `notifications`

| Column | Suggested type | Constraints | Purpose |
|---|---|---|---|
| `id` | BIGINT generated identity | PK | Notification identifier |
| `user_id` | BIGINT | FK → users.id, NOT NULL | Recipient |
| `auction_id` | BIGINT | FK → auctions.id, NOT NULL | Related auction |
| `type` | VARCHAR(40) | NOT NULL | e.g. `outbid`, `winner_declared`, `auction_ended` |
| `message` | TEXT | NOT NULL | Display message |
| `is_read` | BOOLEAN | NOT NULL, default false | Read state |
| `created_at` | TIMESTAMPTZ | NOT NULL, default current timestamp | Creation time |

For MVP, outbid notifications are inserted in the same transaction as the accepted bid. Real-time delivery occurs after commit. A failed WebSocket delivery does not remove the persisted notification.

Suggested index: `(user_id, is_read, created_at DESC)`.

### 2.5 `auction_results`

| Column | Suggested type | Constraints | Purpose |
|---|---|---|---|
| `id` | BIGINT generated identity | PK | Result identifier |
| `auction_id` | BIGINT | FK → auctions.id, NOT NULL, UNIQUE | One result per auction |
| `winner_id` | BIGINT | FK → users.id, NULL allowed | Winner; null if no bids |
| `final_price` | NUMERIC(12,2) | NULL allowed | Highest accepted bid; `NULL` when no bids were accepted |
| `closed_at` | TIMESTAMPTZ | NOT NULL | Closure time |

For an auction with no accepted bids, `winner_id` is `NULL`. **MVP convention:** `final_price = NULL` when no bids were accepted. Do not substitute the starting price: it was an opening threshold, not a sale price. The API returns `winner: null` and `final_price: null`.

## 3. Relationships

- One user can create many auctions; each auction has one seller.
- One user can place many bids; each bid belongs to one bidder.
- One auction can have many bids; each bid belongs to one auction.
- One user can receive many notifications; each notification has one recipient.
- One auction can have many notifications.
- An auction produces zero or one result; a unique constraint on `auction_id` enforces at most one.
- A result may have no winner if the auction received no bids.
- `highest_bidder_id` is nullable before the first accepted bid.

## 4. Integrity constraints and indexes

Required:
- `users.email` is unique.
- All foreign keys are enforced.
- `starting_price > 0`.
- `highest_bid IS NULL` if and only if `highest_bidder_id IS NULL`; otherwise both are non-NULL.
- `min_increment > 0`.
- `end_time > start_time`.
- Bid `amount > 0`.
- `final_price` may be NULL only for a no-bid result; a result with a winner must have a non-NULL final price.
- `auction_results.auction_id` is unique.
- Use `NUMERIC`, not FLOAT/REAL, for money.
- Store timestamps as UTC-aware `TIMESTAMPTZ`.
- Add `bids(auction_id, created_at)` index.
- Add `notifications(user_id, is_read, created_at)` index.

Additional checks belong in service logic:
- Seller cannot bid on own auction.
- First bid ≥ starting price.
- Later bid ≥ current highest + minimum increment.
- Auction must have started and not reached its end time.
- Completed auctions reject bids.

## 5. Transaction boundaries

### Bid transaction
One transaction must:
1. Lock the auction row.
2. Re-read the current state.
3. Validate the bidder and amount.
4. Insert the accepted bid.
5. Update `highest_bid` and `highest_bidder_id`.
6. Insert the outbid notification for the previous highest bidder, if applicable.
7. Commit.

Emit Socket.IO events only after commit.

### Auction closure transaction
One transaction must:
1. Lock/recheck the auction.
2. Confirm it is expired and not already completed.
3. Insert the unique result.
4. Mark the auction completed.
5. Commit.

Emit closure/result events after commit.

## 6. Mermaid rendering note

The diagram is Mermaid. It renders only in a Markdown viewer that supports Mermaid (for example, GitHub Markdown or a VS Code preview with Mermaid support). If the preview shows code instead of a diagram, the Markdown renderer does not support Mermaid; the schema and relationship descriptions remain readable as text.
