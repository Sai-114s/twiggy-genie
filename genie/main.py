"""Genie AI Agent FastAPI entrypoint."""

import json
import os

import httpx
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .agent import GeminiRateLimitError, run_agent_turn
from .schemas import ChatRequest, ChatResponse

app = FastAPI(title="Twiggy Genie Agent")

BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")
cors_origins = [
    o.strip()
    for o in os.getenv("GENIE_CORS_ORIGINS", "http://localhost:5173").split(",")
    if o.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

oauth2_scheme = HTTPBearer()


async def get_authenticated_token(
    credentials: HTTPAuthorizationCredentials = Depends(oauth2_scheme),
) -> str:
    token = credentials.credentials.strip()
    if not token:
        raise HTTPException(status_code=401, detail="Missing Bearer token")

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"{BACKEND_URL}/auth/me",
                headers={"Authorization": f"Bearer {token}"},
            )
    except httpx.RequestError:
        raise HTTPException(status_code=503, detail="Authentication service unavailable")

    if resp.status_code != 200:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    return token


@app.get("/health")
def health():
    return {"status": "healthy", "service": "genie"}


@app.post("/chat", response_model=ChatResponse)
async def chat(
    payload: ChatRequest,
    token: str = Depends(get_authenticated_token),
):
    try:
        result = await run_agent_turn(
            user_message=payload.message,
            token=token,
            session_id=payload.session_id,
        )
    except GeminiRateLimitError as exc:
        raise HTTPException(status_code=429, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    return ChatResponse(
        session_id=result["session_id"],
        reply=result["reply"],
        tool_calls=result.get("tool_calls", []),
    )


@app.post("/chat/stream")
async def chat_stream(
    payload: ChatRequest,
    token: str = Depends(get_authenticated_token),
):
    async def event_gen():
        try:
            result = await run_agent_turn(
                user_message=payload.message,
                token=token,
                session_id=payload.session_id,
            )
            for tc in result.get("tool_calls", []):
                yield f"data: {json.dumps({'type': 'tool_call', 'tool_call': tc})}\n\n"
            reply = result.get("reply", "")
            for i in range(0, len(reply), 40):
                yield f"data: {json.dumps({'type': 'delta', 'text': reply[i:i+40]})}\n\n"
            yield f"data: {json.dumps({'type': 'done', 'session_id': result['session_id']})}\n\n"
        except GeminiRateLimitError as exc:
            yield f"data: {json.dumps({'type': 'error', 'detail': str(exc), 'status': 429})}\n\n"
        except Exception as exc:
            yield f"data: {json.dumps({'type': 'error', 'detail': str(exc), 'status': 400})}\n\n"

    return StreamingResponse(event_gen(), media_type="text/event-stream")
