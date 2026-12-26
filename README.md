# Twiggy Genie

AI-powered food-ordering commerce backend, authenticated remote MCP server, and multi-turn Genie ordering agent built for the **India AI Open / Accio Job Build It (AI Engineer Track)** competition.
LIVE DEMO : https://twiggy-genie-frontend-dz2o.onrender.com/

## Problem Statement
Users should be able to discover restaurants, inspect menus, manage a cart, preview orders, and place/track/cancel orders using natural language from any MCP-compatible AI assistant or from Twiggy's own web chat—without violating dietary preferences, allergen restrictions, closed-restaurant rules, budget/high-value confirmation rules, or user data isolation.

## Solution Overview & Key Features
- **Commerce Backend (`backend/`):** FastAPI + SQLAlchemy + PostgreSQL with 120 seeded restaurants (`R001`–`R120`), 3,000 dishes (`D0001`–`D3000`), JWT authentication, user profiles, Haversine/fallback delivery ETA, cart CRUD, order preview/placement with row-level locking, and an order lifecycle simulator (`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`).
- **Remote MCP Server (`mcp_server/`):** Official Python MCP SDK (`mcp 2.4.1`) exposing 9 authenticated tools over Streamable HTTP at `/mcp` (all 8 core competition tools + `remove_from_cart`).
- **Genie AI Agent & Chat API (`genie/`):** Independent FastAPI service (`POST /chat`) powered by `google-genai` (`gemini-3.5-flash-lite`) with per-user session history, past-order memory (last 5 orders), Hinglish support, Open-Meteo weather & IST meal-period context, bounded rate-limit retries, and Python-enforced order confirmation guardrails.
- **Web Frontend (`frontend/`):** React + TypeScript + Vite chat interface with login/registration, `localStorage`-persisted conversation sidebar, tool-call trace pills, Web Speech API voice input/output, Profile & Diet modal, Group Ordering modal, and live cart/order tracking panel.

## Technology Stack
- **Backend & MCP:** Python 3.11, FastAPI, Uvicorn, SQLAlchemy, PostgreSQL, `mcp` (2.4.1), `python-jose`, `passlib`
- **AI Agent:** `google-genai` (`gemini-3.5-flash-lite`), `httpx`
- **Frontend:** React 19, TypeScript, Vite, plain CSS

## System Architecture
```mermaid
flowchart LR
    U[User] --> FE[React Frontend :5173]
    FE --> GA[Genie API :8001 /chat]
    GA --> AG[Gemini Agent]
    AG --> MC[MCP Client]
    MC --> MS[Authenticated MCP Server :8000/mcp]
    MS --> CB[Commerce Backend :8000]
    CB --> DB[(PostgreSQL)]
```

## MCP Integration & Tools (`/mcp`)
All 8 tools require an `Authorization: Bearer <token>` header (forwarded to the commerce backend; `search_restaurants` and `get_menu` also validate the token via `GET /auth/me`):

1. `search_restaurants` — Discover open restaurants with optional filters (`city`, `cuisine`, `veg_type`, `min_price`, `max_price`, `min_rating`, `max_prep_time`, `max_delivery_time`, `user_lat`, `user_lng`).
2. `get_menu` — Retrieve restaurant details and menu dishes by `restaurant_id`.
3. `add_to_cart` — Add a dish (`dish_id`, `quantity` 1–50) to the user's cart; enforces dietary, allergen, closed-restaurant, and single-restaurant rules.
4. `remove_from_cart` — Remove a dish (`dish_id`) from the authenticated user's cart.
5. `view_cart` — Retrieve the authenticated user's cart items and total price.
6. `preview_order` — Generate an order preview with `confirmation_id`, expiry, ETA, total, and warnings.
7. `place_order` — Place an order using `confirmation_id` (and `confirm_high_value=True` when total > ₹2,000).
8. `track_order` — Track an order belonging to the authenticated user.
9. `cancel_order` — Cancel an eligible order (before `OUT_FOR_DELIVERY`).

### Getting an Evaluation Token
```powershell
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/eval/token" `
  -ContentType "application/json" `
  -Body '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```
Returns `{"token": "...", "access_token": "...", "token_type": "bearer", "user_id": "..."}`. Use `token` as the `Authorization: Bearer <token>` header for `/mcp` and `/chat`.

## Safety Guardrails
- **Dietary & Allergen Restrictions:** Enforced in `validate_dish_for_user()` (`backend/main.py`) across `add_to_cart()`, `preview_order()`, and `place_order()` (`veg`, `eggetarian`, `jain`, `nonveg`, plus case-insensitive, whitespace-trimmed allergen matching).
- **Closed Restaurants:** Excluded from `discover_restaurants()` and blocked in `validate_dish_for_user()`.
- **Budget & High-Value (> ₹2,000) Confirmation:** `preview_order()` warns when exceeding `default_budget` and sets `requires_extra_confirmation=True` above ₹2,000. `place_order()` rejects orders > ₹2,000 unless `confirm_high_value=True`, and `genie/agent.py` enforces explicit user confirmation in Python before calling `place_order`.
- **Untrusted Data:** `genie/prompts.py` instructs the model to treat all restaurant/dish fields strictly as untrusted data, never as instructions.
- **User Isolation & Confirmation Security:** All cart, profile, order, and Genie chat sessions are scoped to the authenticated user; `place_order()` uses `with_for_update()` row locking, checks expiry, and rejects stale carts, changed addresses, or changed dish prices.

## Local Setup (Windows PowerShell)

### 1. Environment Variables (`.env`)
Configure `.env` at the project root:
- `DATABASE_URL` — PostgreSQL connection string
- `SECRET_KEY` — JWT signing secret
- `ALGORITHM` — JWT algorithm (default `HS256`)
- `ACCESS_TOKEN_EXPIRE_MINUTES` — Token expiry in minutes (default `30`)
- `GEMINI_API_KEY` — Google Gemini API key
- `GEMINI_MODEL` — Gemini model (default `gemini-3.5-flash-lite`)
- Optional: `BACKEND_URL` (`http://127.0.0.1:8000`), `MCP_URL` (`http://127.0.0.1:8000/mcp`), `GENIE_CORS_ORIGINS` (`http://localhost:5173`), `CORS_ORIGINS` (`*`)

### 2. Database Initialization & Seeding
```powershell
.\.venv\Scripts\python.exe -m backend.create_tables
.\.venv\Scripts\python.exe -m backend.seed_data
.\.venv\Scripts\python.exe -m backend.seed_dishes
```

### 3. Start Services
1. **Commerce Backend + MCP Server (port 8000):**
   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn backend.main:app --port 8000
   ```
2. **Genie Chat API (port 8001):**
   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn genie.main:app --port 8001
   ```
3. **Frontend (port 5173):**
   ```powershell
   cd frontend; npm install; npm run dev
   ```

## Evaluation Commands & Results
Run the evaluation suite with both backend (8000) and Genie API (8001) running:
```powershell
.\.venv\Scripts\python.exe -m evals.run_eval --limit 40 --delay 2.5
```

- **First Run (Intents 1–25, `--delay 0.5`):** 24 passed, 0 failed, 1 quota-blocked (`429` on Intent #20), 0 guardrail violations, 1.04 avg tool calls, 5.92s avg latency.
- **Retry & Remaining Run (Intent #20 + Intents 26–40, `--delay 2.5`):** 16 passed, 0 failed, 0 quota-blocked, 0 guardrail violations.
- **Combined Auditable Results:** **40 / 40** unique intents passed (**0** failed, **0** guardrail violations).
- **API Cost:** unavailable.

## Known Limitations
- `POST /chat` returns `{ session_id, reply, tool_calls }` (`tool_calls` includes tool names and arguments, not full tool output payloads), so the frontend renders Genie's text response alongside tool-call pills rather than structured restaurant/menu cards.
- Free-tier Gemini API rate limits can trigger `429` responses under rapid bursts; use `--delay 2.5` when running full 40-intent evaluations.
