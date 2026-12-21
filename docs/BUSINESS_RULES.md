# LiveBid — Business Rules and Auction Lifecycle

**Version:** 1.1 (implementation-ready revision)  
**Purpose:** Define authoritative rules for auction creation, bidding, notifications, closure, and winner declaration.

## 1. Auction statuses

The MVP uses three statuses. Status transitions are maintained by the backend; the scheduler updates persisted status, while API reads may derive an effective status from timestamps to avoid stale display:

| Status | Meaning |
|---|---|
| `upcoming` | Current server time is before `start_time` |
| `active` | Current server time is at or after `start_time` and before `end_time` |
| `completed` | Auction has been closed and its result persisted |

Transitions:
- `upcoming` → `active` when server time reaches `start_time`.
- `active` → `completed` when server time reaches `end_time` and the closure transaction succeeds.
- `completed` is terminal.

A single dedicated scheduler process/container runs the periodic status activation and auction-closure job. It uses the same backend code and database; it is not a separate microservice and must not be started in every web worker. The bid endpoint independently checks `start_time`, `end_time`, and completion state, so scheduler delay cannot allow early or late bids.

The server is authoritative for status and time. The frontend may display a countdown but cannot decide whether bidding is allowed.

## 2. Auction creation rules

1. Only an authenticated user can create an auction.
2. The seller identity comes from the authenticated session/token, never from a client-supplied `seller_id`.
3. Title and description are required.
4. `starting_price` must be greater than zero.
5. `min_increment` must be greater than zero.
6. `end_time` must be later than `start_time`.
7. Timestamps are interpreted and stored as UTC.
8. Initial status is derived from server time:
   - `upcoming` if now < start time.
   - `active` if start time ≤ now < end time.
   - Creation of an already-expired auction should be rejected.
9. The seller cannot bid on their own auction.

## 3. Bid eligibility

A bid is eligible only when all conditions are true:
- The bidder is authenticated.
- The auction exists.
- The bidder is not the auction seller.
- The auction has started.
- Current server time is strictly earlier than `end_time`.
- The auction is not completed.
- The amount is a valid positive decimal monetary value.
- The amount meets the current minimum bid.

The server must ignore client-supplied `highest_bid`, `highest_bidder_id`, status, or acceptance timestamp.

## 4. Minimum bid calculation

### 4.1 First bid
If the auction has no accepted bids:

`minimum_required_bid = starting_price`

The first accepted bid must satisfy:

`bid_amount >= starting_price`

### 4.2 Subsequent bids
If at least one accepted bid exists:

`minimum_required_bid = current_highest_bid + min_increment`

The next accepted bid must satisfy:

`bid_amount >= minimum_required_bid`

The backend calculates the minimum using the latest database state while holding the auction row lock. Do not calculate it from a value supplied by the browser.

## 5. Concurrent bidding

All bids for the same auction must be serialized using a database transaction and PostgreSQL row lock.

Required sequence:
1. Begin transaction.
2. Select the auction row `FOR UPDATE`.
3. Read current status, end time, highest bid, and highest bidder.
4. Validate bidder and bid amount.
5. Save the previous highest bidder in memory.
6. Insert the accepted bid.
7. Update the auction's highest bid and highest bidder.
8. If there was a previous highest bidder and that user is different from the current bidder, insert an outbid notification.
9. Commit.
10. Only after commit, emit `new_bid` and `outbid` events.

If validation fails, roll back and make no changes.

A request waiting for the lock must validate against the newly committed state after it acquires the lock. This prevents two bids from both being accepted based on the same stale highest bid.

## 6. Bid acceptance and history

- Only accepted bids are stored in the `bids` table.
- A rejected bid does not change the auction, bid history, or notification state.
- The server assigns the bid timestamp.
- Monetary amounts use PostgreSQL `NUMERIC` and are serialized as exact decimal strings in APIs/events.
- Bid history is retained and returned in a deterministic order with pagination.

## 7. Outbid notifications

When a new accepted bid replaces a previous highest bid:
1. Identify the previous highest bidder before updating the auction.
2. Insert an `outbid` notification for that user in the same transaction as the bid and auction update.
3. Commit all changes together.
4. Emit the notification over the previous bidder's private Socket.IO room after commit.

If real-time delivery fails, the persisted notification remains available through `GET /api/notifications`. WebSocket delivery is not the durable notification store.

## 8. Auction countdown and expiry

- API responses include the authoritative `end_time` in UTC.
- The frontend calculates and displays remaining time from that timestamp.
- The frontend timer is informational only.
- The bid endpoint checks server time on every submission and rejects a bid at or after `end_time`.
- A background scheduler periodically finds expired auctions and closes them.

## 9. Auction closure

Closure must be idempotent and transactional.

Required process:
1. Find an auction whose `end_time` has passed and which is not completed.
2. Begin a transaction and lock/recheck the auction row.
3. If it is already completed, do nothing.
4. Determine the winner from the current highest accepted bid/highest bidder.
5. Insert one `auction_results` record.
6. Set auction status to `completed`.
7. Commit.
8. Emit `auction_ended`; emit `winner_declared` with winner details or null as appropriate.

Database protection:
- `auction_results.auction_id` must have a unique constraint.
- `winner_id` must allow `NULL` for an auction with no accepted bids.
- Result insertion and status update occur in the same transaction.

For the MVP, run one scheduler instance. Do not start an independent scheduler in every Flask worker. If the system later runs multiple backend instances, coordinate the scheduler or implement safe database locking/claiming.

## 10. Winner and no-bid behavior

- The winner is the user associated with the highest accepted bid at closure.
- The final price is the highest accepted bid.
- If no bids were accepted, the auction closes with `winner_id = NULL`.
- **MVP convention:** `final_price = NULL` when no bids were accepted. The starting price is an opening threshold, not a sale price. The result/API returns `winner = null` and `final_price = null`.
- A completed auction cannot receive new bids.

## 11. Notification types

MVP notification types:
- `outbid`
- `auction_ended`
- `winner_declared`

Notifications belong to a user and an auction. The recipient can mark their own notification as read. A user cannot read or update another user's private notifications.

## 12. Security and trust boundaries

- All bid validation occurs on the server.
- Never trust browser-provided user IDs, seller IDs, highest bids, statuses, or timestamps.
- Require authentication for bid submission and notification access.
- Authorize Socket.IO room membership.
- Never allow clients to emit trusted server events such as `new_bid`, `auction_ended`, or `winner_declared`.
- Store password hashes, not plaintext passwords.
- Do not log credentials, access tokens, or secrets.

## 13. Error behavior

| Condition | Expected behavior |
|---|---|
| Not authenticated | Reject with `401` |
| Auction does not exist | Reject with `404` |
| Seller bids on own auction | Reject with `403` |
| Auction has not started | Reject with a clear conflict/validation response |
| Auction has ended | Reject with `409` or consistent business error |
| Auction completed | Reject with `409` |
| Bid below minimum | Reject with `422` or consistent validation error |
| Invalid decimal amount | Reject with `400`/`422` |
| Database transaction fails | Roll back; do not emit acceptance events |
| WebSocket delivery fails after commit | Keep committed bid and persisted notification; clients can recover via REST |

## 14. Decisions to finalize before implementation

The MVP rules are defined. The following implementation choices are fixed for this version:
1. Currency code and monetary precision/scale: choose one supported currency and use `NUMERIC(12,2)` consistently before migrations.
2. JWT policy: 30-minute access token, no refresh token in MVP; users log in again after expiry. Frontend keeps the bearer token in memory (not localStorage); all protected REST and Socket.IO connections validate it. Apply login rate limiting (initial target: 5 failed attempts per account/IP per 15 minutes, with generic error responses).
3. Completed auctions are retained indefinitely for the MVP.
