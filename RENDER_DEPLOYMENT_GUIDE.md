# Twiggy Genie — Render Deployment Guide

## 1. Deployment Architecture
- **`twiggy-genie-backend`** (Render Web Service, Free): FastAPI Commerce API + Streamable HTTP MCP Server (`/mcp`) + `/api/eval/token`.
- **`twiggy-genie-genie`** (Render Web Service, Free): Genie AI Agent (`POST /chat`).
- **`twiggy-genie-frontend`** (Render Static Site, Free): React + Vite SPA (`frontend/dist`).
- **PostgreSQL:** Render Free PostgreSQL (or Neon/Supabase free tier).

## 2. Build & Start Commands
- **Backend:** Build `pip install -r requirements.txt` | Start `uvicorn backend.main:app --host 0.0.0.0 --port $PORT` | Health `/health`
- **Genie:** Build `pip install -r requirements.txt` | Start `uvicorn genie.main:app --host 0.0.0.0 --port $PORT` | Health `/health`
- **Frontend:** Build `cd frontend && npm install && npm run build` | Publish `frontend/dist` | SPA Rewrite `/* -> /index.html`

## 3. Database Setup & Seeding (One-Time, Idempotent)
Run in the Backend service Shell (or locally pointing `DATABASE_URL` to your cloud Postgres):
```bash
python -m backend.create_tables
python -m backend.seed_data
python -m backend.seed_dishes
```

## 4. Deployment Order & Manual Steps
1. Push your latest code to GitHub (`Sai-114s/twiggy-genie`).
2. Create a PostgreSQL database (Render Postgres or Neon) and copy its `DATABASE_URL`.
3. In Render, click **New → Blueprint**, connect your GitHub repo (`render.yaml`), and fill in:
   - `twiggy-genie-backend`: `DATABASE_URL`, `BACKEND_URL` (its `https://...onrender.com` URL).
   - `twiggy-genie-genie`: `GEMINI_API_KEY`, `BACKEND_URL`, `MCP_URL` (`https://<backend>.onrender.com/mcp`), `GENIE_CORS_ORIGINS` (`https://<frontend>.onrender.com`).
   - `twiggy-genie-frontend`: `VITE_BACKEND_URL`, `VITE_GENIE_API_URL`.
4. Run the 3 database init/seed commands above.
5. Verify `https://<backend>.onrender.com/health`, `https://<backend>.onrender.com/mcp`, and `https://<frontend>.onrender.com`.

## 5. Estimated Monthly Cost & Free-Tier Limitations
- **Estimated cost:** **$0/month** on Render Free tier.
- **Limitations:** Free Web Services spin down after 15 minutes of inactivity (first request after idle takes ~30–50s); Render Free PostgreSQL expires after 90 days (use Neon/Supabase free tier for longer persistence).
