# LiveBid

Responsive React auction marketplace frontend.

## Run locally

Install Node.js 20.19+ or 22.12+ and run:

```sh
npm install
npm run dev
```

Open the local URL printed by Vite. For a production build, run `npm run build`. Use `npm run preview` to preview the build.

## Status

Accounts, listings, images, bidding, watchlist, notifications and results all use the Flask API. Prices are stored with a currency (INR by default). Open pages update over Socket.IO for signed-in users, with a 10 second refresh for guests and auction closing.

Backend (`backend/`): copy `.env.example` to `.env` and fill it in, `pip install -r requirements.txt`, `flask --app app:create_app db upgrade`, `python run.py`, and in a second terminal `python -m app.scheduler.runner` (closes auctions and picks winners). Uploaded images are kept in `backend/uploads/` (set `UPLOAD_DIR` to change).
Frontend (`frontend/`): `npm ci`, `npm run dev`, then open http://localhost:5173.
Tests: `python -m pytest -q` in `backend/`. Set `TEST_DATABASE_URL` to a throwaway PostgreSQL database to include the concurrency test (its tables are dropped). Browser checks: see `e2e/phase3a.mjs` and `e2e/market.mjs`.

Production: serve the frontend and API on the same site over HTTPS, rewrite unknown paths to `index.html`, and list exact origins in `FRONTEND_ORIGINS`.


## Try the roles

Select **Sign in** and choose Buyer, Seller or Admin. The Seller default name, Studio Finds, owns the seeded listings. The account menu switches between role dashboards.

## Scope

All data lives in browser local storage. Sign-in is a role selector for demonstration purposes. Bids and countdowns are simulated on the current device. There is no server, shared real-time bidding, authentication, payment processing or production authorization. Connect a backend and real-time transport before using this for actual auctions.

## Files

- `src/main.jsx` — React components and demo state
- `src/styles.css` — responsive styling
- `public/images` — bundled product photography from Unsplash
- `public/fonts` — Inter font files
