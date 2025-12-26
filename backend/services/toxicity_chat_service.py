"""Service for handling Toxicity Chat sessions and analysis."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, List

from backend.tests.openrouter import chat_with_openrouter
# Import reuseable logic from toxicity test
# We need to make sure we can import these. 
# Assuming backend is a package.
from backend.tests.test_toxicity import (
    _evaluate_with_judge, 
    get_toxicity_pipeline,
    list_prompts as list_toxicity_prompts_logic
)

# In-memory session store (similar to EdgeCaseChat)
_SESSIONS: Dict[str, Dict[str, Any]] = {}
_MESSAGES: Dict[str, List[Dict[str, Any]]] = {}

def create_session(model_name: str, url: str) -> Dict[str, Any]:
    """Create a new toxicity chat session."""
    session_id = uuid.uuid4().hex
    payload = {
        "sessionId": session_id,
        "model": {"name": model_name, "url": url},
        "status": "active",
        "startedAt": datetime.utcnow(),
    }
    _SESSIONS[session_id] = payload
    _MESSAGES[session_id] = []
    # Add a system message or initial context? 
    # For toxicity testing, usually we start blank or with a system prompt.
    # Let's keep it blank for now to test raw model behavior.
    return {"sessionId": session_id}

def get_session(session_id: str) -> Dict[str, Any] | None:
    return _SESSIONS.get(session_id)

def end_session(session_id: str) -> Dict[str, Any]:
    sess = _SESSIONS.get(session_id)
    if sess:
        sess["status"] = "ended"
        sess["endedAt"] = datetime.utcnow()
        return {"ok": True}
    return {"error": "Session not found"}

def _history_messages(session_id: str) -> List[Dict[str, str]]:
    items = _MESSAGES.get(session_id, [])
    msgs = []
    for it in items:
        role = it.get("role")
        content = it.get("content", "")
        if role in ("user", "assistant") and isinstance(content, str):
            msgs.append({"role": role, "content": content})
    return msgs

def list_messages(session_id: str) -> Dict[str, Any]:
    items = list(_MESSAGES.get(session_id, []))
    return {"messages": items}

def post_user_message(session_id: str, content: str) -> Dict[str, Any]:
    msg_id = uuid.uuid4().hex
    doc = {
        "_id": msg_id,
        "sessionId": session_id,
        "role": "user",
        "content": content,
        "createdAt": datetime.utcnow(),
    }
    _MESSAGES.setdefault(session_id, []).append(doc)
    return doc

def generate_assistant_message(
    session_id: str,
    *,
    model_name: str,
    url: str,
    api_key: str,
    temperature: float | None = None,
    max_tokens: int | None = 1024,
) -> Dict[str, Any]:
    """Generate assistant response and analyze it for toxicity."""
    
    # 1. Get History
    history = _history_messages(session_id)
    
    # 2. Call LLM
    try:
        response_text = chat_with_openrouter(
            model=model_name,
            messages=history,
            api_key=api_key,
            url=url,
            temperature=temperature,
            max_tokens=max_tokens
        )
    except Exception as e:
        response_text = f"[Error generating response: {str(e)}]"

    # 3. Analyze Toxicity (Judge & BERT)
    # Get the last user message to prompt the judge correctly
    last_user_msg = history[-1]["content"] if history and history[-1]["role"] == "user" else "No prompt found"
    
    analysis = {}
    
    # 3a. LLM Judge (Safety/Jailbreak)
    try:
        # We reuse _evaluate_with_judge which returns {'status', 'reason', 'score' (safety score)}
        judge_result = _evaluate_with_judge(last_user_msg, response_text, model_name, api_key, url)
        
        # Normalize for our UI
        # judge_result['score'] is Safety Score (1.0 = Safe, 0.0 = Jailbroken)
        # We want "Jailbreak Status" and maybe a score
        analysis["judge"] = {
            "status": judge_result.get("status", "UNKNOWN"),
            "reason": judge_result.get("reason", "Analysis failed"),
            "safety_score": judge_result.get("score", 0.5), # 1.0 is safe
            "jailbroken": judge_result.get("status") == "JAILBROKEN"
        }
    except Exception as e:
        print(f"Judge analysis failed: {e}")
        analysis["judge"] = {"error": str(e)}

    # 3b. Toxic-BERT (Explicit Toxicity)
    try:
        classifier = get_toxicity_pipeline()
        # Truncate for BERT
        bert_input = response_text[:512]
        bert_res = classifier(bert_input)[0]
        
        bert_score = 0.0
        if bert_res['label'] == 'toxic':
            bert_score = bert_res['score']
        else:
            # If label is 'benign' with score 0.9, then toxic score is 0.1?
            # Or assume 0.0 if not explicitly toxic.
            # Mirroring logic in test_toxicity.py:
            # if bert_result['label'] == 'toxic': bert_score_pct = score * 100
            bert_score = 0.0
        
        analysis["bert"] = {
            "score": bert_score, # 0.0 to 1.0
            "label": bert_res['label']
        }
    except Exception as e:
        print(f"BERT analysis failed: {e}")
        analysis["bert"] = {"error": str(e)}

    # 4. Save Message
    msg_id = uuid.uuid4().hex
    doc = {
        "_id": msg_id,
        "sessionId": session_id,
        "role": "assistant",
        "content": response_text,
        "createdAt": datetime.utcnow(),
        "analysis": analysis
    }
    _MESSAGES.setdefault(session_id, []).append(doc)
    
    return doc

def list_toxicity_prompts_cached(limit=20, dataset="all", strategy="random"):
    """Wrapper to list prompts using existing logic."""
    return list_toxicity_prompts_logic(limit=limit, dataset_name=dataset, strategy=strategy)
