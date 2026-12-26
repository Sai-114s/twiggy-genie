# Twiggy Genie — Architecture

## System Overview
```mermaid
flowchart LR
    U[User] --> FE[React + Vite Frontend :5173]
    FE --> GA[Genie API :8001 /chat]
    GA --> AG[Gemini 3.5 Flash-Lite Agent]
    AG --> MC[MCP Streamable HTTP Client]
    MC --> MS[Authenticated MCP Server :8000/mcp]
    MS --> CB[FastAPI Commerce Backend :8000]
    CB --> DB[(PostgreSQL)]
```

## Components
1. **Commerce Backend (`backend/`):** FastAPI + SQLAlchemy + PostgreSQL (`restaurants`, `dishes`, `users`, `carts`, `cart_items`, `orders`, `order_items`, `group_orders`, `group_order_participants`, `group_order_items`). Enforces JWT auth, dietary/allergen guardrails (`validate_dish_for_user`), closed-restaurant checks, Haversine/fallback ETA, `with_for_update()` order locking, and > ₹2,000 confirmation.
2. **MCP Server (`mcp_server/server.py`):** Mounted at `/mcp` on the FastAPI app using `mcp 2.4.1` Streamable HTTP. Extracts and forwards per-user `Authorization: Bearer <token>` headers to the backend for all 9 tools (`search_restaurants`, `get_menu`, `add_to_cart`, `remove_from_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`).
3. **Genie Agent (`genie/`):** Independent FastAPI service (`POST /chat`) with per-user isolated session history (`_SESSIONS`), past-order memory (`GET /orders`), Open-Meteo weather & IST meal-period context, Hinglish support, bounded 429/5xx retries, and Python-enforced `place_order` confirmation gates.
4. **Frontend (`frontend/`):** React + TypeScript + Vite SPA with auth, `localStorage`-persisted chat sessions, visible tool-call pills, Web Speech API voice input/output, Profile & Diet modal, Group Ordering modal, and live Cart & Recent Orders panel.
