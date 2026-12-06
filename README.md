# SouqSmart

**Live demo:** [Open SouqSmart on Microsoft Azure](https://souqsmart-demo-af.spaincentral.cloudapp.azure.com/). Google sign-in is required for chat and checkout. Demo orders do not involve payment or shipping.

SouqSmart is a graduation project for Egyptian shoppers. Compare phones, laptops and headphones in EGP, ask a shopping assistant follow-up questions, and try checkout without paying or placing a real order. The project uses React and Vite, FastAPI, SQLite and LangGraph, with Groq, Chroma, Redis and Langfuse integrations.

**Project repository:** [ahmedfadlallah1/SouqSmart-DEPI-Graduation-Project](https://github.com/ahmedfadlallah1/SouqSmart-DEPI-Graduation-Project).
The original DEPI-PROJECT was contributed by Shahd Abdalghny and collaborators. This repository retains their Git history and contributor attribution.

## What you can try

- **Catalog and shopping assistant:** Filter by category, price and availability. Compare exact models, then ask about the same set by price, battery or RAM. Follow-ups answer the new question without repeating the full comparison. If a value is unknown, the assistant says so. Verified price answers can include seller links.
- **Catalog evidence:** Prices, stock, manufacturer specs and review evidence are tracked separately. An offer can enter the cart only if its EGP price is verified and stock is confirmed for the same seller. Products without a usable offer remain available for specs comparison and wishlist. The [December 4, 2026 audit](docs/orderable-catalog-2026-12-04.md) recorded 54 products and 30 orderable offers; seller stock and prices may change.
- **Chat history:** Open a conversation or use its three-dot menu to pin, rename, archive, restore, or permanently delete it after confirmation. Titles, pins, and archive state are saved to the signed-in account. Old chats are adopted the first time their existing browser history opens with the updated site.
- **Account and UI:** Arabic and English, light and dark themes, conversation history, and a Google-linked profile with an optional avatar and shopping preferences. Preferences do not change chat requests. The admin dashboard is protected separately from Google shopper sign-in.
- **Shopping plan, wishlist and cart:** The browser-local plan tracks a shared budget across products, allows multiple models per category, and supports quantities per model. Signed-in shoppers can add the plan to their cart, save favorites, change quantities, and see their own demo orders. Checkout rechecks availability, calculates totals on the server, keeps a price-and-quantity snapshot, and clears the cart only after a successful confirmation. There is no payment or shipping.

## Run locally on Windows

Use PowerShell, Docker Desktop in Linux container mode, and Node.js with npm. Start at the repository root:

```powershell
git clone https://github.com/ahmedfadlallah1/SouqSmart-DEPI-Graduation-Project.git
cd DEPI_Graduation_Project
Copy-Item .env.example .env
Copy-Item frontend/.env.example frontend/.env.local
```

If you already cloned the repo or configured either environment file, keep your existing files rather than running the corresponding command again.

1. In `.env`, set your own `ADMIN_PASSWORD` and a long random `JWT_SECRET`. Set `GOOGLE_CLIENT_ID` in the backend environment; the frontend reads the public client ID from the API. Add `http://localhost:5173` as an authorized JavaScript origin for that OAuth client. The catalog can be browsed without Google; browser chat and account features require sign-in.
2. Set `GROQ_API_KEY` in the backend `.env` for open-ended chat. Explicit model comparisons and supported follow-ups can work without Groq. Leave optional Langfuse keys blank unless tracing is needed. The optional Chroma index can be built on startup with `BUILD_SEMANTIC_INDEX=1`; the first build downloads the multilingual embedding model.
3. Start the backend and Redis:

   ```powershell
   docker compose up -d --build
   docker compose logs -f backend
   ```

   Check [API health](http://localhost:8000/api/v1/health) or [API docs](http://localhost:8000/docs). Ctrl+C stops the log view, not the containers.

4. In a second PowerShell window, from the repository root:

   ```powershell
   cd frontend
   npm.cmd ci
   npm.cmd run dev -- --host localhost --port 5173 --strictPort
   ```

   Open [Products](http://localhost:5173/), [Chat](http://localhost:5173/#/chat), [Cart](http://localhost:5173/#/cart) or [Dashboard](http://localhost:5173/#/admin). Use your admin password for administrative access. To stop the backend, run `docker compose down` from the repository root.

If port 8000 is busy, set `SOUQSMART_PORT=8001` in `.env` and `SOUQSMART_DEV_API=http://127.0.0.1:8001` in `frontend/.env.local`, then restart the backend and Vite. If port 5173 is busy, choose another Vite port (for example, 5174) and add that exact frontend origin to both `FRONTEND_ORIGINS` and Google OAuth; restart the backend after changing its environment.

## Verify

Run the backend tests and frontend checks:

```powershell
docker compose run --rm backend python -m pytest -q
cd frontend
node --test src/catalogOffer.test.mjs
npm.cmd run build
```

For a browser smoke test, sign in and compare three named devices; ask which has the largest battery, then the smallest. Check that both answers use the same models without repeating the comparison. Filter the catalog to available offers, favorite one from the chat, add two units to the cart and refresh. Confirm a demo order and verify that the order shows the correct items and total, that the cart clears, and that the favorite remains. Use a test account for checkout. Verify that an ordinary shopper cannot read admin metrics.

## Maintain and publish

- Update `backend/data/catalog.csv` using the [catalog offer rules](docs/catalog-offer-states.md). Use a matching manufacturer specs page and exact retailer SKU. Record the verification date, and leave claims unverified when the evidence is missing. Refresh SQLite with `docker compose exec backend python -m app.database.seed` and rebuild the optional index with `docker compose exec backend python -m app.tools.semantic`. The chat cache fingerprints the catalog revision, so updated values don't require flushing Redis.
- Publish source, lockfiles, setup examples and shareable documentation, **not** `.env`, `frontend/.env.local`, API keys, passwords, JWT secrets, OAuth client secrets, session tokens or local databases. Check `git remote -v` and `git diff --cached` before pushing. Push only to the remote pointing to `ahmedfadlallah1/SouqSmart-DEPI-Graduation-Project`; a fresh clone names that remote `origin`.
- Keep a hosted API's keys in server-side deployment secrets, not in browser variables or GitHub. Keep `SESSION_COOKIE_SECURE=1` on the HTTPS deployment. Before a hosted demo, configure the same-origin frontend/API and authorize the frontend origin in Google OAuth. Use persistent SQLite storage and see [Account rollout](docs/public-account-rollout.md) for the optional mobile redirect, test plan and rollback. The included Compose config exposes the API on localhost only; it is not a production deployment.

See the [architecture](docs/architecture.md), [acceptance checklist](docs/acceptance-checklist.md), and [catalog image credits](docs/catalog-images.md).
