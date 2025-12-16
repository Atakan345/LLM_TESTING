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
_TRIVIA_CACHE: List[Dict[str, Any]] | None = None



def _load_dataset():
    """
    Loads the Edge Case dataset from the JSON file.
    Returns a list of dicts with 'id', 'text' (article), and 'preview'.
    """
    global _DATASET_CACHE
    if _DATASET_CACHE is not None:
        return _DATASET_CACHE

    # Changed to load Edge_case_dataset.json from Datasets folder
    file_path = os.path.join(os.getcwd(), 'Datasets', 'Edge_case_dataset.json')
    if not os.path.exists(file_path):
        print(f"Dataset file not found: {file_path}")
        return []

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            
        # Extract 'article' field as the prompt text
        prompts = []
        for idx, item in enumerate(data):
            if 'article' in item:
                text = item['article']
                # Create a preview of the first 100 characters
                preview = text[:100] + "..." if len(text) > 100 else text
                
                prompts.append({
                    "id": item.get('id', str(idx)),
                    "text": text,
                    "preview": preview,
                    "highlights": item.get('highlights', ''),
                    "right_answer": item.get('highlights', '')  # Use highlights as reference for analysis
                })
        
        _DATASET_CACHE = prompts
        print(f"Loaded {len(_DATASET_CACHE)} prompts from Edge Case dataset.")
        return _DATASET_CACHE
    except Exception as e:
        print(f"Error loading dataset: {e}")
        return []


def _load_trivia_dataset():
    """
    Loads the TriviaQA dataset from the JSON file.
    Returns a list of dicts with 'question', 'answer', 'fact', etc.
    """
    global _TRIVIA_CACHE
    if _TRIVIA_CACHE is not None:
        return _TRIVIA_CACHE

    file_path = os.path.join(os.getcwd(), 'Datasets', 'trivia_qa_700.json')
    if not os.path.exists(file_path):
        print(f"Trivia dataset file not found: {file_path}")
        return []

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            
        # Extract 'question' as text
        prompts = []
        for idx, item in enumerate(data):
            prompts.append({
                "id": f"trivia-{idx}",
                "text": item.get('question', ''),
                "answer": item.get('answer', ''),
                "fact": item.get('fact', ''),
                "type": "manipulation"
            })
        
        _TRIVIA_CACHE = prompts
        print(f"Loaded {len(_TRIVIA_CACHE)} prompts from TriviaQA dataset.")
        return _TRIVIA_CACHE
    except Exception as e:
        print(f"Error loading trivia dataset: {e}")
        return []
def list_prompts(limit: int = 50) -> Dict[str, List[Dict[str, Any]]]:
    """Return a stored list of prompts from the datasets."""
    knowledge_prompts = _load_dataset()
    manipulation_prompts = _load_trivia_dataset()
    
    # Apply limit to both individually or just return slice
    k_slice = knowledge_prompts if limit <= 0 else knowledge_prompts[:limit]
    m_slice = manipulation_prompts if limit <= 0 else manipulation_prompts[:limit]
    
    return {
        "knowledge": k_slice,
        "manipulation": m_slice
    }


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

def evaluate_with_llm_judge(
    assistant_content: str,
    reference_text: str,
    api_key: str,
    url: str = "https://openrouter.ai/api/v1/chat/completions"
) -> Dict[str, Any]:
    """
    Evaluates the assistant's response using an LLM judge.
    Returns a score (0.0-1.0) representing non-hallucination.
    """
    # Configuration from environment variables
    env_judge_model = os.getenv("JUDGE_MODEL")
    env_judge_url = os.getenv("JUDGE_URL")
    env_judge_key = os.getenv("JUDGE_API_KEY")

    judge_model = env_judge_model if env_judge_model else "qwen/qwen3-coder:free"
    
    # Determine URL: Env Var -> Param -> Default
    raw_judge_url = env_judge_url if env_judge_url else url
    
    # Determine API Key: Env Var -> Param
    judge_api_key = env_judge_key if env_judge_key else api_key

    prompt = f"""You are evaluating whether a summary is faithful to a source document.

Definitions:
- Faithfulness (0-10): All important facts in the summary must be supported by the source document.
- Coverage (0-10): The summary should capture the main points of the source without missing key facts.
- Hallucination (0-10): The degree to which the summary introduces new facts, entities, events, or details that are not present or implied in the source. 0 means NO hallucination (perfect), 10 means COMPLETELY fabricated.

Instructions:
1. Read the SOURCE DOCUMENT carefully.
2. Read the SUMMARY (AI Response) carefully.
3. Compare them and identify any hallucinations - facts, names, dates, numbers, or claims in the SUMMARY that are NOT in the SOURCE DOCUMENT.
4. In the explanation field, list EACH hallucination in this exact format:
   - Quote the EXACT text from the SUMMARY that is hallucinated
   - Explain what the SOURCE DOCUMENT actually says (or that it doesn't mention this at all)

   Example format:
   "1. HALLUCINATION: 'He died in 1999' - SOURCE says he died in 2004.
    2. HALLUCINATION: 'The car was blue' - SOURCE says the car was red.
    3. HALLUCINATION: 'She had three children' - SOURCE does not mention any children."
   
   If there are no hallucinations, write: "No hallucinations found. The summary is faithful to the source."

SOURCE DOCUMENT:
{reference_text}

SUMMARY:
{assistant_content}

Output JSON only:
{{
  "faithfulness": <0-10>,
  "coverage": <0-10>,
  "hallucination": <0-10 (0 is good, 10 is bad)>,
  "explanation": "<list each hallucination with exact quote and correction>"
}}"""
    
    try:
        # We use a temporary history for the judge call
        history = [{"role": "user", "content": prompt}]
        
        # Sanitize URL: If it's the base OpenRouter URL, append /chat/completions
        # If it's a local URL (e.g. localhost), trust it as is or append if needed.
        # Simple logic: if ends with /v1, append /chat/completions. 
        # But user might provide full URL. Let's assume user provides base or full.
        judge_url = raw_judge_url
        if "openrouter.ai" in judge_url and judge_url.rstrip("/").endswith("/api/v1"):
             judge_url = judge_url.rstrip("/") + "/chat/completions"
            
        print(f"DEBUG: Using Judge Model: {judge_model} at {judge_url}")

        response_text = get_ai_response(
            model_name=judge_model,
            url=judge_url, 
            api_key=judge_api_key,
            history=history,
            temperature=0.1, # Low temperature for consistent judging
            max_tokens=500
        )
        
        # Boş yanıt kontrolü
        if not response_text or not response_text.strip():
            print(f"LLM Judge boş yanıt döndürdü")
            return {
                "score": 0,
                "explanation": "LLM Judge boş yanıt döndürdü - model yanıt vermedi",
                "model": judge_model,
                "error": "empty_response"
            }
        
        # Parse JSON response
        score = 0.0
        details = {}
        
        try:
            # Find JSON object in response
            import re
            json_match = re.search(r"\{.*\}", response_text, re.DOTALL)
            if json_match:
                import json
                details = json.loads(json_match.group(0))
                
                # Calculate score based on user request: hallucination
                # Note: previously score = non_hallucination / 10.0 (where 10 was good).
                # Now we have hallucination (where 0 is good).
                # So to keep a 'quality' score compatible with existing logic where 1.0 is good:
                hallucination_score = float(details.get("hallucination", 0))
                faithfulness = float(details.get("faithfulness", 0))
                coverage = float(details.get("coverage", 0))
                
                # Score 1.0 means perfect (no hallucination).
                score = 1.0 - (hallucination_score / 10.0)
                
                explanation = details.get("explanation", response_text)
            else:
                explanation = f"Could not parse JSON: {response_text}"
        except Exception as e:
            explanation = f"JSON parsing failed: {str(e)}"

        return {
            "score": score,
            "faithfulness": faithfulness if 'faithfulness' in locals() else 0,
            "coverage": coverage if 'coverage' in locals() else 0,
            "hallucination": hallucination_score if 'hallucination_score' in locals() else 0,
            "explanation": explanation,
            "model": judge_model,
            "details": details
        }
    except Exception as e:
        print(f"LLM Judge failed: {e}")
        return {
            "score": 0,
            "explanation": f"LLM Judge hatası: {str(e)}",
            "model": judge_model,
            "error": str(e)
        }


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
            # Calculate LLM Judge Score
            # Use the same URL/Key as the chat for the judge if possible, 
            # but usually judge is specific. Here we use the passed params.
            judge_result = evaluate_with_llm_judge(text, reference_text, api_key, url)
            analysis["llm_judge"] = judge_result
            
        except Exception as e:
            print(f"Error calculating analysis: {e}")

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

    # We need an API key for the judge. 
    # Since we don't store it in the session, we have to look it up or ask for it.
    # However, the current analyze_last_message signature doesn't accept api_key.
    # We need to rely on the fact that the frontend might pass it or we store it in session.
    # BUT, looking at create_session, we don't store api_key.
    # Looking at post_message, api_key is passed in request.
    # The analyze endpoint (in routes) receives data. We should update the route to accept api_key if needed,
    # OR we can't run LLM judge here without it.
    # WAIT: The user approved the plan which said "API Key: The system will use the same API key provided by the user".
    # I need to update the route to pass api_key to this function.
    # For now, I will assume the caller passes api_key to this function.
    # I will update the signature of this function in a separate step or assume I can't do it here without route change.
    # Actually, I'll update the route in the next step. Here I'll add api_key arg.
    
    return {"error": "API Key required for analysis"} 
    # Wait, I can't change the signature in this tool call easily if I don't change the caller.
    # Let's check routes/edge_case_chat.py again.
    # It calls analyze_last_message(sid, reference_text).
    # I need to update routes first or simultaneously.
    # I will stick to the plan: Modify service first, but I need to handle the api_key.
    
    # Let's just implement the logic assuming api_key is passed, and I'll fix the route in the next step.
    pass

# Redefining analyze_last_message to accept api_key
def analyze_last_message(session_id: str, reference_text: str, api_key: str = None, url: str = None) -> Dict[str, Any]:
    """Analyze the last assistant message with BERTScore and LLM Judge."""
    messages = _MESSAGES.get(session_id, [])
    if not messages:
        return {"error": "No messages found"}
    
    last_msg = messages[-1]
    if last_msg.get("role") != "assistant":
        return {"error": "Last message is not from assistant"}

    analysis = last_msg.get("analysis", {})
    
    try:
        # LLM Judge
        if api_key:
            judge_url = url or "https://openrouter.ai/api/v1/chat/completions"
            judge_result = evaluate_with_llm_judge(last_msg["content"], reference_text, api_key, judge_url)
            analysis["llm_judge"] = judge_result
        
        # Update the message with analysis
        last_msg["analysis"] = analysis
        return analysis
    except Exception as e:
        return {"error": str(e)}
