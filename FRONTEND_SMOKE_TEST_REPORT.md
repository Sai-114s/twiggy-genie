# Twiggy Genie — Frontend Smoke Test Report

## Environment
- **Frontend:** React + TypeScript + Vite (`frontend/`, `http://localhost:5173`)
- **Backend + MCP:** `uvicorn backend.main:app --port 8000` (PostgreSQL)
- **Genie API:** `uvicorn genie.main:app --port 8001`
- **Browser Automation:** Not available in this session

## Smoke Test Matrix

| Area | Test Case | Expected Result | Actual Result | Status |
|---|---|---|---|---|
| Build & Dev | `npm run build` (`tsc -b && vite build`) | Clean TypeScript & Vite bundle | Built in `1.05s` (`32 modules`) | **PASS** |
| Build & Dev | `npm run dev` on `http://localhost:5173` | Serves HTML (`200`) | `HTTP 200` | **PASS** |
| 1. Auth | Register, login, logout, invalid credentials in browser | Auth flows & error banner | No browser automation | **NOT TESTED** |
| 2. Discovery | Search Hyderabad, filters, menu, empty results via UI | Matching results / empty state | No browser automation | **NOT TESTED** |
| 3. Cart | Add, +/- quantity, remove, totals, user isolation in UI | Live cart updates | No browser automation | **NOT TESTED** |
| 4. Genie Chat | 5-turn Hyderabad ordering & explicit confirmation in UI | Tool pills + confirmation gate | No browser automation | **NOT TESTED** |
| 5. Orders | Preview, confirm, history, track, cancel in UI | Status updates in UI | No browser automation | **NOT TESTED** |
| 6. Safety & Errors | Diet, allergen, closed, stale preview, > ₹2,000, backend down | Clear error banners & gates | No browser automation | **NOT TESTED** |

## Manual Testing Checklist (`http://localhost:5173`)
1. **Auth:** Register → auto-login; Sign out → wrong password → error banner; switch User A ↔ User B → verify isolated chat & cart.
2. **Genie Chat:** Send `"Find vegetarian restaurants in Hyderabad"` → ask for menu → add dish → `"Proceed with ordering"` → verify Genie asks for confirmation before placing.
3. **Cart & Orders:** Click **Refresh** → **Preview Order** → verify > ₹2,000 checkbox when applicable → **Confirm & Place Order** → track & cancel via Genie.
4. **Safety & Errors:** Stop `genie` (`8001`) and send a message → verify error banner appears cleanly; check DevTools Console for 0 uncaught errors.

## Bugs Found & Fixes
- None in this step (stale preview fix in `CartPanel.tsx` was already applied and built).

## Remaining Limitations
- Interactive browser UI flows require manual verification in a real browser.

## Final Readiness Assessment
- **Build & APIs:** Ready (`PASS`).
- **Interactive Browser UI:** Pending manual smoke test (`NOT TESTED`).
