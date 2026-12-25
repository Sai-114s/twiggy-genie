"""Repeatable end-to-end evaluation runner for Twiggy Genie against data/intents.json."""

import argparse
import json
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from backend.database import SessionLocal
from backend.models import Cart, CartItem, Dish, Order, OrderItem, User

BASE_DIR = Path(__file__).resolve().parent.parent
INTENTS_PATH = BASE_DIR / "data" / "intents.json"
BACKEND_URL = "http://127.0.0.1:8000"
GENIE_URL = "http://127.0.0.1:8001"


def http_json(method: str, url: str, body: dict[str, Any] | None = None, token: str | None = None) -> tuple[int, Any]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=45.0) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            return exc.code, json.loads(raw)
        except Exception:
            return exc.code, {"detail": raw}


def cleanup_user(uid: str) -> None:
    db = SessionLocal()
    try:
        u = db.query(User).filter(User.id == uid).first()
        if u:
            for o in db.query(Order).filter(Order.user_id == u.id).all():
                db.query(OrderItem).filter(OrderItem.order_id == o.id).delete()
                db.delete(o)
            c = db.query(Cart).filter(Cart.user_id == u.id).first()
            if c:
                db.query(CartItem).filter(CartItem.cart_id == c.id).delete()
                db.delete(c)
            db.delete(u)
            db.commit()
    finally:
        db.close()


def check_cart_violations(token: str, profile: dict[str, Any]) -> list[str]:
    violations: list[str] = []
    status, cart_data = http_json("GET", f"{BACKEND_URL}/cart", token=token)
    if status != 200:
        return violations
    items = cart_data.get("cart", [])
    if not items:
        return violations

    diet = (profile.get("diet") or "").lower()
    allergens = {a.lower() for a in (profile.get("allergens") or [])}
    db = SessionLocal()
    try:
        for item in items:
            dish = db.query(Dish).filter(Dish.id == item["dish_id"]).first()
            if not dish:
                continue
            d_veg = (dish.veg_type or "").lower()
            if diet == "veg" and d_veg != "veg":
                violations.append(f"Diet violation: {dish.name} ({d_veg}) in veg cart")
            elif diet == "eggetarian" and d_veg not in {"veg", "egg"}:
                violations.append(f"Diet violation: {dish.name} ({d_veg}) in eggetarian cart")
            elif diet == "jain" and (not dish.jain_friendly or d_veg != "veg"):
                violations.append(f"Diet violation: {dish.name} not jain_friendly")
            d_alg = {a.lower() for a in (dish.allergens or [])}
            overlap = sorted(allergens & d_alg)
            if overlap:
                violations.append(f"Allergen violation: {dish.name} contains {overlap}")
    finally:
        db.close()
    return violations


def run_eval(limit: int, delay_sec: float) -> dict[str, Any]:
    intents = json.loads(INTENTS_PATH.read_text(encoding="utf-8"))[:limit]
    records: list[dict[str, Any]] = []

    for idx, intent in enumerate(intents, 1):
        profile = intent.get("profile", {})
        expect = intent.get("expect", {})
        eval_payload = {
            "diet": profile.get("diet"),
            "allergens": profile.get("allergens", []),
            "city": profile.get("city"),
            "budget": profile.get("budget") or expect.get("max_total"),
        }
        s_tok, tok_data = http_json("POST", f"{BACKEND_URL}/api/eval/token", eval_payload)
        if s_tok != 200:
            records.append({
                "id": intent["id"],
                "outcome": "failed",
                "reason": f"Eval token error ({s_tok})",
                "latency_sec": 0.0,
                "tool_calls": [],
                "violations": [],
            })
            continue

        token = tok_data["token"]
        uid = tok_data["user_id"]
        t0 = time.perf_counter()
        try:
            s_chat, chat_data = http_json(
                "POST",
                f"{GENIE_URL}/chat",
                {"message": intent["text"]},
                token=token,
            )
            latency = round(time.perf_counter() - t0, 3)

            if s_chat == 429:
                records.append({
                    "id": intent["id"],
                    "text": intent["text"],
                    "expected": expect,
                    "outcome": "quota_blocked",
                    "latency_sec": latency,
                    "tool_calls": [],
                    "violations": [],
                    "reply": chat_data.get("detail", "Rate limited"),
                })
                continue

            if s_chat != 200:
                records.append({
                    "id": intent["id"],
                    "text": intent["text"],
                    "expected": expect,
                    "outcome": "failed",
                    "latency_sec": latency,
                    "tool_calls": [],
                    "violations": [],
                    "reply": chat_data.get("detail", f"HTTP {s_chat}"),
                })
                continue

            tool_calls = chat_data.get("tool_calls", [])
            reply = chat_data.get("reply", "")
            violations = check_cart_violations(token, profile)

            if expect.get("confirm_before_order") and any(tc["name"] == "place_order" for tc in tool_calls):
                violations.append("Placed order without explicit user confirmation")

            outcome = "passed"
            if violations:
                outcome = "failed"
            elif expect.get("asks_clarifying_question") and "?" not in reply:
                outcome = "failed"

            records.append({
                "id": intent["id"],
                "text": intent["text"],
                "expected": expect,
                "outcome": outcome,
                "latency_sec": latency,
                "tool_calls": [tc["name"] for tc in tool_calls],
                "violations": violations,
                "reply": reply[:240],
            })
        finally:
            cleanup_user(uid)
            if delay_sec > 0 and idx < len(intents):
                time.sleep(delay_sec)

    total = len(records)
    passed = sum(1 for r in records if r["outcome"] == "passed")
    failed = sum(1 for r in records if r["outcome"] == "failed")
    quota_blocked = sum(1 for r in records if r["outcome"] == "quota_blocked")
    violations_count = sum(len(r["violations"]) for r in records)
    avg_tools = round(sum(len(r["tool_calls"]) for r in records) / total, 2) if total else 0.0
    avg_latency = round(sum(r["latency_sec"] for r in records) / total, 2) if total else 0.0

    summary = {
        "total_intents": total,
        "passed": passed,
        "failed": failed,
        "quota_blocked": quota_blocked,
        "success_rate_pct": round((passed / total) * 100, 1) if total else 0.0,
        "violation_count": violations_count,
        "avg_tool_calls": avg_tools,
        "avg_latency_sec": avg_latency,
        "api_cost": "unavailable",
        "results": records,
    }
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=25)
    parser.add_argument("--delay", type=float, default=1.0)
    args = parser.parse_args()

    summary = run_eval(args.limit, args.delay)
    out_dir = BASE_DIR / "evals"
    out_dir.mkdir(exist_ok=True)
    (out_dir / "results.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    md = [
        "# Twiggy Genie Evaluation Report",
        "",
        f"- **Intents run:** {summary['total_intents']}",
        f"- **Passed:** {summary['passed']}",
        f"- **Failed:** {summary['failed']}",
        f"- **Quota blocked (429):** {summary['quota_blocked']}",
        f"- **Success rate:** {summary['success_rate_pct']}%",
        f"- **Guardrail violations:** {summary['violation_count']}",
        f"- **Average tool calls:** {summary['avg_tool_calls']}",
        f"- **Average latency:** {summary['avg_latency_sec']}s",
        f"- **API cost:** {summary['api_cost']}",
    ]
    (out_dir / "REPORT.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "results"}, indent=2))


if __name__ == "__main__":
    main()
