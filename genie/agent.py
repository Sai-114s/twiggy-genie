"""Multi-tool Twiggy Genie agent with conversation history and Python-enforced guardrails."""

import asyncio
import hashlib
import os
import re
import uuid
from pathlib import Path
from typing import Any, Optional

from dotenv import load_dotenv
from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from .mcp_client import call_mcp_tool, list_mcp_tools
from .prompts import GENIE_SYSTEM_PROMPT

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
MAX_TOOL_ITERATIONS = 8

ALL_MCP_TOOLS = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
}

_CONFIRM_PATTERN = re.compile(
    r"\b(yes|yeah|yep|confirm|confirmed|place\s+order|place\s+it|proceed|go\s+ahead|ok|okay|sure|do\s+it)\b",
    re.IGNORECASE,
)

# Per-user isolated session store: {(token_hash, session_id): {"contents": [...], "pending_preview": {...} | None}}
_SESSIONS: dict[tuple[str, str], dict[str, Any]] = {}


class GeminiRateLimitError(Exception):
    """Raised when Gemini API rate limit or quota is exhausted after retries."""


def _extract_retry_after(exc: Exception) -> Optional[float]:
    resp = getattr(exc, "response", None)
    headers = getattr(resp, "headers", None) if resp is not None else None
    if headers:
        ra = headers.get("Retry-After") or headers.get("retry-after")
        if ra:
            try:
                return float(ra)
            except ValueError:
                pass
    return None


async def _generate_with_retry(
    client: genai.Client,
    model: str,
    contents: list[Any],
    config: types.GenerateContentConfig,
    max_retries: int = 3,
) -> Any:
    """Call Gemini generate_content with bounded exponential backoff for transient 429/5xx errors."""
    for attempt in range(max_retries + 1):
        try:
            return await asyncio.to_thread(
                client.models.generate_content,
                model=model,
                contents=contents,
                config=config,
            )
        except (genai_errors.ClientError, genai_errors.ServerError) as exc:
            code = getattr(exc, "code", None)
            is_retryable = isinstance(exc, genai_errors.ServerError) or code in (429, 500, 502, 503, 504)
            if not is_retryable or attempt >= max_retries:
                if code == 429:
                    raise GeminiRateLimitError(
                        "Gemini API rate limit or quota exhausted. Please retry shortly."
                    ) from exc
                raise
            delay = _extract_retry_after(exc)
            if delay is None:
                delay = float(2 ** attempt)
            await asyncio.sleep(min(delay, 10.0))


def get_gemini_model() -> str:
    return os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL)


def get_gemini_client() -> genai.Client:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError(
            "GEMINI_API_KEY is not set. Add GEMINI_API_KEY=<your-key> to .env."
        )
    return genai.Client(api_key=api_key)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()[:16]


def _get_session(token: str, session_id: Optional[str]) -> tuple[str, dict[str, Any]]:
    sid = session_id or str(uuid.uuid4())
    key = (_token_hash(token), sid)
    if key not in _SESSIONS:
        _SESSIONS[key] = {"contents": [], "pending_preview": None}
    return sid, _SESSIONS[key]


def _is_explicit_confirmation(user_message: str) -> bool:
    return bool(_CONFIRM_PATTERN.search(user_message or ""))


def _mcp_tools_to_gemini_declarations(
    mcp_tools: list[dict[str, Any]],
    allowed_names: set[str],
) -> list[types.FunctionDeclaration]:
    declarations: list[types.FunctionDeclaration] = []
    for tool in mcp_tools:
        if tool["name"] not in allowed_names:
            continue
        declarations.append(
            types.FunctionDeclaration(
                name=tool["name"],
                description=tool.get("description", ""),
                parameters_json_schema=tool.get("inputSchema")
                or {"type": "object", "properties": {}},
            )
        )
    return declarations


async def run_agent_turn(
    user_message: str,
    token: str,
    session_id: Optional[str] = None,
) -> dict[str, Any]:
    """Run one multi-turn, multi-tool Genie agent turn with Python-enforced confirmation guardrails."""
    if not user_message or not user_message.strip():
        raise ValueError("User message cannot be empty.")

    sid, session = _get_session(token, session_id)
    mcp_tools = await list_mcp_tools(token)
    declarations = _mcp_tools_to_gemini_declarations(mcp_tools, ALL_MCP_TOOLS)
    if not declarations:
        raise RuntimeError("No MCP tools available from MCP server.")

    client = get_gemini_client()
    model = get_gemini_model()
    config = types.GenerateContentConfig(
        system_instruction=GENIE_SYSTEM_PROMPT,
        tools=[types.Tool(function_declarations=declarations)],
        temperature=0.2,
    )

    contents: list[Any] = list(session["contents"])
    contents.append(types.Content(role="user", parts=[types.Part.from_text(text=user_message)]))

    tool_calls_used: list[dict[str, Any]] = []
    user_confirmed = _is_explicit_confirmation(user_message)

    try:
        response = await _generate_with_retry(client, model, contents, config)

        for _ in range(MAX_TOOL_ITERATIONS):
            if not response.function_calls:
                break

            model_content = response.candidates[0].content
            contents.append(model_content)

            tool_response_parts: list[types.Part] = []
            for fc in response.function_calls:
                args = dict(fc.args or {})
                tool_calls_used.append({"name": fc.name, "args": args})

                # Python-enforced confirmation guardrails for place_order
                if fc.name == "place_order":
                    pending = session.get("pending_preview")
                    if not pending:
                        payload: dict[str, Any] = {
                            "error": "Order cannot be placed without calling preview_order first."
                        }
                    elif not user_confirmed:
                        payload = {
                            "error": "Explicit user confirmation is required before placing the order. Show the preview and ask the user to confirm."
                        }
                    elif pending.get("requires_extra_confirmation") and not args.get("confirm_high_value"):
                        payload = {
                            "error": "Order total exceeds ₹2,000. Explicit high-value confirmation (confirm_high_value=True) is required."
                        }
                    else:
                        try:
                            res = await call_mcp_tool(token, fc.name, args)
                            session["pending_preview"] = None
                            payload = {"result": res}
                        except Exception as exc:
                            payload = {"error": str(exc)}
                else:
                    try:
                        res = await call_mcp_tool(token, fc.name, args)
                        if fc.name == "preview_order" and isinstance(res, dict) and "confirmation_id" in res:
                            session["pending_preview"] = {
                                "confirmation_id": res["confirmation_id"],
                                "total_amount": res.get("total_amount", 0),
                                "requires_extra_confirmation": bool(res.get("requires_extra_confirmation")),
                            }
                        payload = {"result": res}
                    except Exception as exc:
                        payload = {"error": str(exc)}

                tool_response_parts.append(
                    types.Part.from_function_response(name=fc.name, response=payload)
                )

            contents.append(types.Content(role="user", parts=tool_response_parts))
            response = await _generate_with_retry(client, model, contents, config)

        if response.candidates and response.candidates[0].content:
            contents.append(response.candidates[0].content)

        session["contents"] = contents[-20:]
        reply_text = (response.text or "").strip()
    except GeminiRateLimitError:
        raise
    except Exception as exc:
        reply_text = f"Sorry, I encountered an error while processing your request: {type(exc).__name__}"

    return {
        "session_id": sid,
        "reply": reply_text,
        "tool_calls": tool_calls_used,
    }


async def run_read_only_search(user_message: str, token: str) -> dict[str, Any]:
    """Backwards-compatible wrapper for read-only search."""
    return await run_agent_turn(user_message, token)
