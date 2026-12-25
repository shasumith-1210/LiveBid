# LiveBid

Responsive React auction marketplace frontend.

## Run locally

Install Node.js 20.19+ or 22.12+ and run:

```sh
npm install
npm run dev
```

Open the local URL printed by Vite. For a production build, run `npm run build`. Use `npm run preview` to preview the build.

## Demo features

- Public marketplace with search, category filters, sorting and auction details
- Live countdowns and local bid placement
- Buyer dashboard with bids, wins, losses, watchlist, notifications and profile
- Seller dashboard with listing creation, image upload, auction controls, bid summaries and results
- Admin panel with demo user and auction controls, reports and reset settings
- Responsive layouts and bundled product images and fonts

## Try the roles

Select **Sign in** and choose Buyer, Seller or Admin. The Seller default name, Studio Finds, owns the seeded listings. The account menu switches between role dashboards.

## Scope

All data lives in browser local storage. Sign-in is a role selector for demonstration purposes. Bids and countdowns are simulated on the current device. There is no server, shared real-time bidding, authentication, payment processing or production authorization. Connect a backend and real-time transport before using this for actual auctions.

## Files

- `src/main.jsx` — React components and demo state
- `src/styles.css` — responsive styling
- `public/images` — bundled product photography from Unsplash
- `public/fonts` — Inter font files
