# Twiggy Genie — Bonus Features Compliance Audit

From the official competition brief:
- **Bonus pool:** `+30` points (*"Any bonus feature, working live"*)
- **Listed bonus features:**
  1. **Voice ordering (speech in and out)**
  2. **Hinglish**
  3. **Group orders where friends add items from a shared link**
  4. **Suggestions based on time of day or weather**

## Audit Table

| Bonus Feature | Official Points | Status | Existing Evidence | Missing Work |
|---|---|---|---|---|
| **Hinglish Support** | +30 pool | **PARTIAL** | `gemini-3.5-flash-lite` in `genie/agent.py` natively understands Hinglish and calls the 8 MCP tools. | Explicit Hinglish response instruction in `genie/prompts.py` + live Hinglish multi-turn test. |
| **Time-of-Day / Weather Suggestions** | +30 pool | **NOT IMPLEMENTED** | `genie/agent.py` has `datetime` / `search_restaurants`. | Time-of-day/weather helper or Open-Meteo API tool + prompt guidance; no backend/MCP changes needed if handled in Genie. |
| **Voice Ordering (Speech In & Out)** | +30 pool | **NOT IMPLEMENTED** | `frontend/src/App.tsx` has text composer. | Browser `Web Speech API` (`SpeechRecognition` + `speechSynthesis`) mic button, permission/error handling, and mute toggle. |
| **Group Orders (Shared Link)** | +30 pool | **NOT IMPLEMENTED** | `backend/models.py` has single-user `Cart` (`user_id` unique). | New `GroupCart` / `GroupCartItem` tables, share-link endpoints, and UI view (high regression risk). |

## Recommended Implementation Order (by Effort, Risk & Live-Demo Impact)
1. **Hinglish Support** (Lowest effort, zero regression risk — 1 line in `genie/prompts.py` + quick test).
2. **Voice Ordering (Speech In & Out)** (Low-medium effort, frontend-only in `App.tsx`, zero backend/MCP risk).
3. **Time-of-Day / Weather Suggestions** (Low-medium effort, `genie/agent.py` only using free Open-Meteo API + `datetime`).
4. **Group Orders (Shared Link)** (Highest effort & schema/isolation risk; skip unless time permits).
