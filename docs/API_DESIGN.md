# LiveBid API Reference

This document inventories routes found in the current Flask blueprints. All API paths are under `/api` unless noted. Protected routes require a valid access JWT unless otherwise stated. Request and response fields can evolve with the implementation; consult the route code and tests for exact validation and response payloads.

## Authentication — `/api/auth`

| Method | Path | Purpose |
|---|---|---|
| POST | `/register` | Register buyer or seller account and initiate email verification |
| POST | `/verify-email` | Verify email using the verification token |
| POST | `/resend-verification` | Resend verification email |
| POST | `/login` | Authenticate and issue access token plus refresh cookies |
| GET | `/csrf` | Obtain CSRF token value for refresh/logout requests |
| POST | `/refresh` | Rotate refresh session and issue a new access token |
| POST | `/logout` | Revoke session family and clear cookies |
| GET | `/me` | Return current authenticated user information |
| POST | `/change-password` | Change password for authenticated user |
| POST | `/forgot-password` | Request a password reset email |
| POST | `/reset-password` | Complete password reset using reset token |

See [Authentication](AUTHENTICATION.md) for token and cookie details.

## Auctions — `/api/auctions`

| Method | Path | Purpose / access |
|---|---|---|
| POST | `/` | Seller creates an auction (seller role + JWT) |
| GET | `/` | Public auction listing; supports pagination, status, category, search and sort parameters |
| GET | `/{auction_id}` | Public auction detail |
| PUT | `/{auction_id}` | Seller updates own eligible upcoming auction (JWT) |
| DELETE | `/{auction_id}/soft-delete` | Seller removes own eligible upcoming auction with no bids (JWT) |
| DELETE | `/{auction_id}` | Seller cancels own eligible upcoming auction with no bids (JWT) |
| GET | `/{auction_id}/result` | Retrieve result; may finalize an expired auction if scheduler has not yet done so |

Listing query parameters implemented include `page`, `per_page`, `status`, `category`, `search`, and `sort`. Supported status filters include `upcoming`, `active`, `completed`, and `cancelled`; supported sorts include `newest`, `ending`, `lowest`, `highest`, and `bids`.

## Bidding — `/api/auctions`

| Method | Path | Purpose |
|---|---|---|
| POST | `/{auction_id}/bids` | Submit authenticated bid |
| GET | `/{auction_id}/bids` | Retrieve auction bid history |

Bid submission is server-validated and transactionally serialized using a PostgreSQL auction-row lock. See [Business Rules](BUSINESS_RULES.md).

## Current user — `/api/me`

| Method | Path | Purpose |
|---|---|---|
| GET | `/auctions` | Current user's seller auctions |
| GET | `/bids` | Current user's bid activity |
| GET | `/watchlist` | Retrieve current user's watchlist |
| PUT | `/watchlist/{auction_id}` | Add auction to watchlist |
| DELETE | `/watchlist/{auction_id}` | Remove auction from watchlist |

## Notifications — `/api/notifications`

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | Retrieve current user's notifications |
| PATCH | `/{notification_id}/read` | Mark one notification as read |
| POST | `/read-all` | Mark all current user's notifications as read |
| DELETE | `/{notification_id}` | Delete one current user's notification |

## Uploads — `/api/uploads`

| Method | Path | Purpose / access |
|---|---|---|
| POST | `/` | Seller image upload; JWT, seller role, and 30-per-hour rate limit |
| GET | `/{key}` | Retrieve uploaded or preset image |

The backend limits request body size to 3 MiB (`MAX_CONTENT_LENGTH`).

## Administration — `/api/admin`

All listed routes require an authenticated administrator role.

| Method | Path | Purpose |
|---|---|---|
| GET | `/overview` | Platform overview metrics |
| GET | `/users` | List users |
| GET | `/auctions` | List auctions for administration |
| GET | `/auctions/{auction_id}` | Administrative auction detail |
| DELETE | `/auctions/{auction_id}/soft-delete` | Administrative auction deletion |
| PATCH | `/users/{user_id}/status` | Change user account status |

## Health checks

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Application process health |
| GET | `/health/db` | Database connectivity check |

## Socket.IO

Socket.IO is served by the Flask backend at `/socket.io/` through Nginx.

| Direction | Event | Purpose |
|---|---|---|
| Client → server | connection `auth.token` | Access JWT supplied during connection handshake |
| Client → server | `join_auction` | Request membership in an existing auction room using `{ "auction_id": number }` |
| Server → client | `new_bid` | Broadcast accepted bid update after database commit |
| Server → client | `outbid` | Notify a previous highest bidder after a newer bid commits |
| Server → client | `auction_ended` | Broadcast auction completion |
| Server → client | `winner_declared` | Broadcast winner information when applicable |

The server authenticates Socket.IO connections against the access token and live refresh-token session family. Joining an auction room requires an authenticated active user. Bids are created only through the REST bid endpoint.
