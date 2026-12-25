# Twiggy Genie Evaluation Report

## First Run (Intents 1–25)
- **Intents run:** 25
- **Passed:** 24
- **Failed:** 0
- **Quota blocked (`429`):** 1 (Intent #20)
- **Guardrail violations:** 0
- **Average tool calls:** 1.04
- **Average latency:** 5.92s

## Retry & Remaining Run (Intent #20 + Intents 26–40)
- **Intents run:** 16
- **Passed:** 16
- **Failed:** 0
- **Quota blocked (`429`):** 0
- **Guardrail violations:** 0

## Combined Auditable Summary (All 40 Unique Intents)
- **Unique intents tested:** 40 / 40
- **Passed:** 40 / 40 (100.0% across first run + retry/remaining run)
- **Failed:** 0
- **Guardrail violations:** 0
- **API cost:** unavailable

## Rerun Commands
Start `backend.main:app` on port `8000` and `genie.main:app` on port `8001`, then run:
```powershell
.\.venv\Scripts\python.exe -m evals.run_eval --limit 40 --delay 2.5
```
