"""
FastAPI server — exposes:
    GET  /                — web/chat.html
    GET  /favicon.ico     — web/favicon.svg (also served at /favicon.svg)
    GET  /health          — {"ok": true}
    GET  /models          — list of available model profiles
    POST /chat            — SSE stream: sources, delta tokens, done

Run:
    uvicorn server:app --host 0.0.0.0 --port 8000 --app-dir src

Then open: http://localhost:8000/
"""
from __future__ import annotations

import base64
import json
import os
import secrets
from pathlib import Path
from typing import List, Literal, Optional

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from pydantic import BaseModel

from config import DEFAULT_MODEL_KEY, list_profiles
from rag import Retriever, stream

ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "web"

app = FastAPI(title="Accounting-RAG")


# Routes that bypass the auth gate so monitoring tools / browsers can probe.
_PUBLIC_PATHS = frozenset({"/health", "/favicon.ico", "/favicon.svg"})


@app.middleware("http")
async def basic_auth_middleware(request: Request, call_next):
    """HTTP Basic auth — opt-in via env. Disabled when RAG_PASS is unset, so
    local dev and the existing eval/chat scripts keep working unchanged. When
    set, every non-public route requires `RAG_USER:RAG_PASS` credentials."""
    expected_pass = os.getenv("RAG_PASS", "")
    if not expected_pass or request.url.path in _PUBLIC_PATHS:
        return await call_next(request)

    auth = request.headers.get("Authorization", "")
    unauthorized = Response(
        "Unauthorized", status_code=401,
        headers={"WWW-Authenticate": 'Basic realm="Accounting-RAG"'},
    )
    if not auth.startswith("Basic "):
        return unauthorized
    try:
        decoded = base64.b64decode(auth[6:]).decode("utf-8")
    except Exception:
        return unauthorized
    user, _, password = decoded.partition(":")
    expected_user = os.getenv("RAG_USER", "cfo")
    if not (secrets.compare_digest(user, expected_user)
            and secrets.compare_digest(password, expected_pass)):
        return unauthorized
    return await call_next(request)

# Lazy singleton so the heavy load (FAISS + SentenceTransformer) only happens
# once at first request — shared across every model.
_retriever: Optional[Retriever] = None


def _get_retriever() -> Retriever:
    global _retriever
    if _retriever is None:
        _retriever = Retriever()
    return _retriever


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    query: str
    model: Optional[str] = None  # model key (e.g. "gemma3:12b")
    history: Optional[List[Message]] = None


@app.get("/")
def index() -> FileResponse:
    return FileResponse(WEB_DIR / "chat.html")


@app.get("/favicon.ico")
@app.get("/favicon.svg")
def favicon() -> FileResponse:
    # Serve the SVG for both paths — modern browsers handle SVG favicons fine
    # even when requested as /favicon.ico, as long as the content-type is set.
    return FileResponse(WEB_DIR / "favicon.svg", media_type="image/svg+xml")


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/models")
def models() -> JSONResponse:
    return JSONResponse({
        "default": DEFAULT_MODEL_KEY,
        "models": list_profiles(),
    })


@app.post("/chat")
def chat(req: ChatRequest) -> StreamingResponse:
    retriever = _get_retriever()
    history = [m.model_dump() for m in req.history] if req.history else None

    def gen():
        first = True
        for delta, hits, profile in stream(req.query, model_key=req.model,
                                           retriever=retriever,
                                           history=history):
            if first:
                payload = {
                    "type": "sources",
                    "model": profile.key,
                    "top_k": profile.top_k,
                    "sources": [
                        {
                            "n": i + 1,
                            "score": h.score,
                            "id": h.id,
                            "metadata": h.metadata,
                            "content": h.content or "",
                        } for i, h in enumerate(hits)
                    ],
                }
                yield f"data: {json.dumps(payload)}\n\n"
                first = False
            if delta:
                yield f"data: {json.dumps({'type': 'delta', 'text': delta})}\n\n"
        yield "data: {\"type\": \"done\"}\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream")
