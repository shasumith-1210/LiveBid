# LiveBid — Entity Relationship Diagram

The diagram reflects the SQLAlchemy models currently registered under `backend/app/models/`. Some operational metadata columns are summarized rather than shown individually.

```mermaid
erDiagram
    USERS ||--o{ AUCTIONS : sells
    USERS ||--o{ BIDS : places
    USERS ||--o{ NOTIFICATIONS : receives
    USERS ||--o{ WATCHLIST_ITEMS : owns
    USERS ||--o{ REFRESH_TOKENS : has
    USERS ||--o{ EMAIL_VERIFICATION_TOKENS : verifies_with
    USERS ||--o{ PASSWORD_RESET_TOKENS : resets_with
    USERS ||--o{ AUCTION_RESULTS : wins

    AUCTIONS ||--o{ BIDS : contains
    AUCTIONS ||--o{ NOTIFICATIONS : references
    AUCTIONS ||--o{ WATCHLIST_ITEMS : watched_in
    AUCTIONS ||--o| AUCTION_RESULTS : produces

    BIDS ||--o{ NOTIFICATIONS : references

    USERS {
        int id PK
        string username UK
        string email UK
        string password_hash
        string full_name
        string role
        boolean is_active
        boolean is_verified
        datetime created_at
        datetime updated_at
    }

    AUCTIONS {
        int id PK
        int seller_id FK
        string title
        text description
        numeric starting_price
        numeric minimum_increment
        numeric highest_bid
        int highest_bidder_id FK
        datetime start_time
        datetime end_time
        string status
        string category
        string currency
        string image_key
        datetime deleted_at
    }

    BIDS {
        int id PK
        int auction_id FK
        int bidder_id FK
        numeric amount
        datetime created_at
    }

    NOTIFICATIONS {
        int id PK
        int user_id FK
        int auction_id FK
        int bid_id FK
        string notification_type
        string message
        boolean is_read
        datetime created_at
    }

    AUCTION_RESULTS {
        int id PK
        int auction_id FK
        int winner_id FK
        numeric final_price
        datetime completed_at
    }

    WATCHLIST_ITEMS {
        int user_id PK
        int auction_id PK
        datetime created_at
    }

    REFRESH_TOKENS {
        int id PK
        int user_id FK
        string family
        string token_hash UK
        string csrf_hash
        datetime expires_at
        datetime revoked_at
    }

    EMAIL_VERIFICATION_TOKENS {
        int id PK
        int user_id FK
        string token_hash UK
        datetime expires_at
        datetime used_at
    }

    PASSWORD_RESET_TOKENS {
        int id PK
        int user_id FK
        string token_hash UK
        datetime expires_at
        datetime used_at
    }
```

## Relationship notes

- `Auction.seller_id`, `Auction.highest_bidder_id`, and deletion/restoration actor fields reference `users.id`.
- `Bid` belongs to one auction and one bidder.
- `Notification` belongs to one user and may reference an auction and bid.
- `AuctionResult.auction_id` is a unique foreign key, enforcing at most one result per auction. `winner_id` and `final_price` are nullable for a no-bid auction; a check constraint keeps the pair consistent.
- `WatchlistItem` uses `(user_id, auction_id)` as a composite primary key. Both columns are also foreign keys.
- Refresh, email-verification, and password-reset tokens store hashes rather than raw token values.
- Auction deletion/restoration/permanent-deletion actor and timestamp columns are omitted from the diagram for readability.
