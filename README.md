# SouqSmart

SouqSmart is a graduation project for Egyptian shoppers. It compares phones, laptops and headphones in EGP. The app uses React and Vite, FastAPI, SQLite, LangGraph, optional Groq, Chroma, Redis and Langfuse.

Upstream: [Shahd-Abdalghny/DEPI-PROJECT](https://github.com/Shahd-Abdalghny/DEPI-PROJECT). This repository preserves the original Git history and contributors. The catalog is a demonstration dataset, not a store, checkout or live price feed.

## What changed

| Area | What the user gets |
| --- | --- |
| Chat context | Compare named products and ask about the same set again. The assistant retrieves the latest catalog rows for that set instead of searching for new products. |
| Prices and comparisons | Lowest price, battery and best value are separate questions. Catalog prices are rendered beside the correct model; the AI does not write price claims. Partial matches name missing products; ambiguous names require clarification. |
| Filters | Inclusive minimum and maximum EGP prices, brand preferences and mandatory noise cancelling. A mandatory condition excludes unknown values; no above-budget results are inserted silently. |
| Saved conversations | SQLite stores the messages, product IDs and preferences per authenticated user and conversation. The browser reopens the last conversation and lets you switch or start a new one. The same account and browser are needed to rediscover conversation IDs. |
| Shopping list | Add a phone, laptop or headphones from the catalog or chat, replace or remove a choice, and see the total and remaining shared budget. It's browser-local and isn't a purchase. |
| Catalog and UI | Filters and retry on the catalog page; Arabic chat replies, right-to-left text based on the message, and safe bold rendering. Unknown specs and unavailable prices are distinct. |
| RAG and ranking | Category-specific specs and Arabic labels are included in the search index. Laptop ranking uses a documented CPU family-tier rule, not a benchmark. |
| Catalog evidence | Separate fields for specs, price and review sources and their verification date. Demo review text is not displayed as real review evidence. Unverified prices remain labeled demo data. |
| Cache and monitoring | The cache includes a fingerprint of the current catalog. The dashboard counts chat requests, searches, explicit comparisons, follow-ups and errors separately. The cache script measures request count, hits, misses and latency. |

## Run on Windows

Requirements: Docker Desktop running in Linux container mode and Node.js with npm. Use PowerShell in the repository.

### 1. Configure

```powershell
Copy-Item .env.example .env
Copy-Item frontend/.env.example frontend/.env.local
```

Open `.env` and set a unique `ADMIN_PASSWORD` and a long random `JWT_SECRET`. Set `GOOGLE_CLIENT_ID` in `.env` and the same ID as `VITE_GOOGLE_CLIENT_ID` in `frontend/.env.local` for Google sign-in. Add `http://localhost:5173` as an authorized JavaScript origin in the Google OAuth client. Set `GROQ_API_KEY` for AI interpretation of open-ended shopping questions. Leave optional Langfuse settings empty unless you use that service.

The catalog, structured recommendations and health endpoint do not need a Groq key or Google sign-in. Chat in the browser requires Google sign-in. The app can answer explicit full-model comparisons and supported follow-ups without Groq; shorthand and open-ended chat need it.

### 2. Start the backend

```powershell
docker compose up -d --build
docker compose logs -f backend
```

The first Docker build downloads Python dependencies. If port 8000 is already in use, set `SOUQSMART_PORT=8001` in `.env` and `SOUQSMART_DEV_API=http://127.0.0.1:8001` in `frontend/.env.local`, then restart both services. Check [API health](http://localhost:8000/api/v1/health) or [API docs](http://localhost:8000/docs). Press Ctrl+C to exit the log view; the containers stay up.

Optional: set `BUILD_SEMANTIC_INDEX=1` in `.env` and recreate the backend container to build the Chroma index at startup. The multilingual embedding model is downloaded on first build. With no current index, the catalog still uses its exact filters and rule-based score.

### 3. Start the frontend

In a second PowerShell window:

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev -- --host localhost
```

Open [catalog](http://localhost:5173/), [chat](http://localhost:5173/#/chat) or [admin dashboard](http://localhost:5173/#/admin). If port 5173 is occupied, use `npm.cmd run dev -- --host localhost --port 5174 --strictPort`, include `http://localhost:5174` in `FRONTEND_ORIGINS`, and allow that origin in Google OAuth as well. Use the admin password from `.env`. To stop the backend, run `docker compose down` from the repository root.

## Verify the changes

Commands from the repository root:

```powershell
docker compose run --rm backend python -m pytest -q
cd frontend
npm.cmd run build
```

The backend tests use their own temporary SQLite database, fake Redis, fake model calls and fake embeddings. They don't need live service credentials. For the browser demo, sign in and:

1. Ask `قارن أسعار Infinix Note 40 و Xiaomi Redmi Note 14 و Xiaomi Redmi 14C`.
2. Go back to the catalog and return to chat, or refresh the page.
3. Ask `مين أرخص واحد من التلاتة دول؟`. The fixture answer is **Xiaomi Redmi 14C at 6,000 EGP**. The same three options should still appear. That price is demo data, not a verified store price.
4. In the catalog, filter by category and EGP range, then add a laptop and a pair of headphones to the same list. Set a budget and check the total and remainder after replacing or removing an item.
5. Ask for headphones with required noise cancelling. Try a budget that matches nothing and verify no invalid product is suggested.

For an optional cache benchmark with live Redis and chat, set `SOUQSMART_SESSION_TOKEN` only in your local shell to a valid test-session bearer token, then run `docker compose exec -e SOUQSMART_SESSION_TOKEN backend python scripts/measure_cache.py --url http://localhost:8000/api/v1/chat --repeats 4`. Do not paste the token into any shared report. Clear it from the shell when done. Use a fresh test cache or wait for the old entries to expire if there are no misses.

## Update catalog evidence

Edit `backend/data/catalog.csv` and use this checklist for each exact model and storage variant:

- `spec_url`: manufacturer or official product spec page.
- `price_url`: actual Egyptian listing for that SKU and price. If no matching listing is confirmed, leave the source empty and the value unverified (or leave the price empty).
- `review_url`: source for a genuine customer review. Only use short, accurate excerpts, and leave the excerpt and source empty if not available.
- `verified_on`: actual date the sources were checked (YYYY-MM-DD). `last_updated` is the catalog record date, not a proof of external verification.

See the [17-point acceptance checklist](docs/acceptance-checklist.md) and [catalog evidence status](docs/catalog-evidence.md). Never mark a demo value verified just because a product page exists. After updating the CSV, run:

```powershell
docker compose exec backend python -m app.database.seed
docker compose exec backend python -m app.tools.semantic
```

## What belongs on GitHub

Commit the source, tests, lockfiles, config **examples**, documentation and shareable catalog evidence. Do not commit `.env`, `frontend/.env.local`, virtual environments, `node_modules`, build output, chat databases, or secrets and benchmark tokens. The repo is public; review new files before staging. Use `git status` and `git diff --cached` before each push. In this Windows clone, the `origin` remote stays pointed at upstream; use `git push ahmed HEAD:main` for the destination project. If you clone this GitHub repository directly, push to your own `origin` instead. The API listens on localhost in the included Compose configuration; do not expose the local admin or chat database to the public internet.

The optional Langfuse integration sends traces to the configured provider. Don't enable it for real shopper conversations until privacy and retention requirements are set. This demo stores histories in a local SQLite file; it is not a production privacy or deployment setup.

Architecture: [overview](docs/architecture.md) · [diagram](docs/architecture.svg)

See the [catalog image audit and photo credits](docs/catalog-images.md) for artwork sources and illustration status.

## Shopper profile

Sign in with Google and open **Account → Profile** to edit your display name and optional shopping preferences. Your sign-in email is read-only. You can upload a JPG, PNG, or WebP up to 8 MB; the app stores a resized JPEG, or uses your Google picture/initials if you remove it. Changes are stored in SQLite against your verified Google subject and restored after sign-in. Preferences are not used to alter chat requests. Existing databases gain the profile table automatically on backend startup; no manual reset is needed. Rebuild the backend image so it installs Pillow before starting this version.

## Wishlist, cart, and demo orders

Sign in to save products from either chat or the catalog, add quantities to your cart, and see your demo orders. The existing Shopping plan is still a budget tool with one product per category; its saved budget and choices are not replaced by the cart. Use **Add plan to cart** to transfer its products at the catalog prices the server currently has. Demo checkout does not take payment or arrange shipping. It saves a dated snapshot of names, quantities, and unit prices and clears the cart only after a successful confirmation.

The server scopes wishlist, cart, and order access to the verified shopper identity. It calculates totals from SQLite catalog records and handles duplicate checkout requests safely. Existing databases get the new tables on backend startup; no reset is needed.
