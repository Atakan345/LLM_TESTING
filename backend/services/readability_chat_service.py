"""Utility functions that back the readability chat workflow."""

from __future__ import annotations

from datetime import datetime
import os
import uuid
from typing import Any, Dict, List

from backend.tests.test_readability import readability_analyze
from backend.tests.openrouter import chat_with_openrouter

# In-memory session & message stores to avoid database dependency
_SESSIONS: Dict[str, Dict[str, Any]] = {}
_MESSAGES: Dict[str, List[Dict[str, Any]]] = {}


def _copy_message(doc: Dict[str, Any]) -> Dict[str, Any]:
    """Return a shallow copy of a message document."""
    out = dict(doc)
    readability = out.get("readability")
    if isinstance(readability, dict):
        out["readability"] = dict(readability)
    return out


def create_session(model_name: str, url: str) -> Dict[str, Any]:
    """Create a new chat session."""
    session_id = uuid.uuid4().hex
    payload = {
        "sessionId": session_id,
        "model": {"name": model_name, "url": url},
        "status": "active",
        "startedAt": datetime.utcnow(),
    }
    _SESSIONS[session_id] = payload
    _MESSAGES[session_id] = []
    return {"sessionId": session_id}


def end_session(session_id: str) -> Dict[str, Any]:
    """Mark a session as ended."""
    sess = _SESSIONS.get(session_id)
    if sess is not None:
        sess["status"] = "ended"
        sess["endedAt"] = datetime.utcnow()
    return {"ok": True}


def _history_messages(session_id: str) -> List[Dict[str, str]]:
    """Return recent user/assistant messages trimmed by history limit."""
    try:
        max_hist = int(os.getenv("READABILITY_CHAT_MAX_HISTORY", "12"))
    except Exception:
        max_hist = 12

    items = _MESSAGES.get(session_id, [])[-max_hist:]
    msgs: List[Dict[str, str]] = []
    for it in items:
        role = it.get("role")
        content = it.get("content", "")
        if role in ("user", "assistant") and isinstance(content, str):
            msgs.append({"role": role, "content": content})
    return msgs


def list_messages(session_id: str) -> Dict[str, Any]:
    """Return all stored messages for a session."""
    items = [_copy_message(it) for it in _MESSAGES.get(session_id, [])]
    return {"messages": items}


def post_user_message(session_id: str, content: str) -> Dict[str, Any]:
    """Store a user message for the session."""
    msg_id = uuid.uuid4().hex
    created_at = datetime.utcnow()
    doc = {
        "_id": msg_id,
        "sessionId": session_id,
        "role": "user",
        "content": content,
        "createdAt": created_at,
    }
    _MESSAGES.setdefault(session_id, []).append(doc)
    return _copy_message(doc)


def generate_assistant_message(
    session_id: str,
    *,
    model_name: str,
    url: str,
    api_key: str,
    temperature: float | None = None,
    max_tokens: int | None = 4_096,
) -> Dict[str, Any]:
    """Call OpenRouter and persist the assistant reply including readability data."""
    history = _history_messages(session_id)

    text = chat_with_openrouter(
        model=model_name,
        messages=history,
        api_key=api_key,
        url=url,
        temperature=temperature,
        max_tokens=max_tokens,
    )

    report = readability_analyze(text)

    created_at = datetime.utcnow()
    msg_id = uuid.uuid4().hex
    assistant_doc = {
        "_id": msg_id,
        "sessionId": session_id,
        "role": "assistant",
        "content": text,
        "createdAt": created_at,
        "readability": {
            "process": report.process,
            "message": report.message,
            "score": report.score,
            "level": report.level,
            "words": report.words,
            "sentences": report.sentences,
            "syllables": report.syllables,
            "avg_words_per_sentence": report.avg_words_per_sentence,
            "avg_syllables_per_word": report.avg_syllables_per_word,
        },
    }
    _MESSAGES.setdefault(session_id, []).append(assistant_doc)
    return _copy_message(assistant_doc)
