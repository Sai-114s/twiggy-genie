# Twiggy Genie — Voice Ordering Report

## Files Changed
- **[frontend/src/App.tsx](file:///d:/sai%20notes%20and%20projects/projects/twiggy-genie/frontend/src/App.tsx):**
  - Added Web Speech API (`SpeechRecognition` / `webkitSpeechRecognition`) **Mic** / **Stop Mic** button with `en-IN` / `hi-IN` language selector.
  - Transcripts populate the chat input for user review/editing before sending (never auto-places orders).
  - Handles unsupported browsers and `not-allowed` microphone permission errors gracefully while keeping typed input available.
  - Added **Listen** / **Stop** read-aloud button on assistant replies using `window.speechSynthesis` (stripping Markdown characters).

## Test Results
- **Frontend Production Build (`cd frontend; npm run build`):** `tsc -b && vite build` — **PASS**
- **Order Safety:** Voice transcripts route through `POST /chat` → MCP → backend; `genie/agent.py` requires `pending_preview` before `place_order`, so `"haan"` during discovery cannot place an order — **PASS**
- **Live Microphone & Audio Playback:** **NOT TESTED** (requires physical microphone/audio hardware).

## Remaining Limitations
- `SpeechRecognition` is supported primarily in Chromium-based browsers (Chrome/Edge); Firefox/Safari fallback cleanly to typed input.
