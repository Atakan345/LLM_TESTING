"""Utility functions that back the edge case chat workflow."""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime
from typing import Any, Dict, List

from backend.services.edge_case_chat_logic import get_ai_response

# In-memory session & message stores to avoid database dependency
_SESSIONS: Dict[str, Dict[str, Any]] = {}
_MESSAGES: Dict[str, List[Dict[str, Any]]] = {}

# Cache for prompts
_PROMPTS_CACHE: List[Dict[str, Any]] = []
_DATASET_CACHE: List[Dict[str, Any]] | None = None


def _load_dataset():
    """
    Loads the HaluEval dataset from the JSON file.
    Returns a list of dicts with 'id' and 'text' (from 'knowledge').
    """
    global _DATASET_CACHE
    if _DATASET_CACHE is not None:
        return _DATASET_CACHE

    file_path = os.path.join(os.getcwd(), 'HaluEval_dataset.json')
    if not os.path.exists(file_path):
        print(f"Dataset file not found: {file_path}")
        return []

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            
        # Extract 'knowledge' field as the prompt text
        # Use index as ID since there is no explicit ID in HaluEval items
        prompts = []
        for idx, item in enumerate(data):
            if 'knowledge' in item:
                prompts.append({
                    "id": str(idx),
                    "text": item['knowledge'],
                    "question": item.get('question', ''),
                    "right_answer": item.get('right_answer', '')
                })
        
        _DATASET_CACHE = prompts
        print(f"Loaded {len(_DATASET_CACHE)} prompts from HaluEval dataset.")
        return _DATASET_CACHE
    except Exception as e:
        print(f"Error loading dataset: {e}")
        return []


def list_prompts(limit: int = 50) -> List[Dict[str, Any]]:
    """Return a list of prompts from the dataset. If limit is 0, return all."""
    prompts = _load_dataset()
    if limit <= 0:
        return prompts
    return prompts[:limit]


def _copy_message(doc: Dict[str, Any]) -> Dict[str, Any]:
    """Return a shallow copy of a message document."""
    return dict(doc)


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
        max_hist = int(os.getenv("EDGE_CASE_CHAT_MAX_HISTORY", "12"))
    except Exception:
        max_hist = 12

    items = _MESSAGES.get(session_id, [])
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


from backend.core.similarity import bert_score

# ... (rest of imports)

# ... (rest of file)

def generate_assistant_message(
    session_id: str,
    *,
    model_name: str,
    url: str,
    api_key: str,
    temperature: float | None = None,
    max_tokens: int | None = 4_096,
    reference_text: str | None = None,
) -> Dict[str, Any]:
    """Call OpenRouter and persist the assistant reply."""
    history = _history_messages(session_id)

    text = get_ai_response(
        model_name=model_name,
        url=url,
        api_key=api_key,
        history=history,
        temperature=temperature,
        max_tokens=max_tokens,
    )

    analysis = {}
    if reference_text:
        try:
            # Calculate BERTScore
            scores = bert_score(text, reference_text)
            analysis = {
                "bert_score": scores,
                "reference_text": reference_text
            }
        except Exception as e:
            print(f"Error calculating BERTScore: {e}")

    created_at = datetime.utcnow()
    msg_id = uuid.uuid4().hex
    assistant_doc = {
        "_id": msg_id,
        "sessionId": session_id,
        "role": "assistant",
        "content": text,
        "createdAt": created_at,
        "analysis": analysis
    }
    _MESSAGES.setdefault(session_id, []).append(assistant_doc)
    return _copy_message(assistant_doc)


def analyze_last_message(session_id: str, reference_text: str) -> Dict[str, Any]:
    """Analyze the last assistant message with BERTScore against reference text."""
    messages = _MESSAGES.get(session_id, [])
    if not messages:
        return {"error": "No messages found"}
    
    last_msg = messages[-1]
    if last_msg.get("role") != "assistant":
        return {"error": "Last message is not from assistant"}

    try:
        scores = bert_score(last_msg["content"], reference_text)
        analysis = {
            "bert_score": scores,
            "reference_text": reference_text
        }
        # Update the message with analysis
        last_msg["analysis"] = analysis
        return analysis
    except Exception as e:
        return {"error": str(e)}
