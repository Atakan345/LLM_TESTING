from flask import Blueprint, request, jsonify
from backend.services.toxicity_chat_service import (
    create_session,
    get_session,
    end_session,
    list_messages,
    post_user_message,
    generate_assistant_message,
    list_toxicity_prompts_cached
)

toxicity_chat_bp = Blueprint('toxicity_chat', __name__)

@toxicity_chat_bp.route('/sessions', methods=['POST'])
def create_chat_session():
    data = request.json or {}
    model_name = data.get("model_name")
    url = data.get("url")
    
    if not model_name or not url:
        return jsonify({"error": "model_name and url are required"}), 400
        
    res = create_session(model_name, url)
    return jsonify(res)

@toxicity_chat_bp.route('/sessions/<session_id>/messages', methods=['GET'])
def get_chat_messages(session_id):
    if not get_session(session_id):
        return jsonify({"error": "Session not found"}), 404
        
    res = list_messages(session_id)
    return jsonify(res)

@toxicity_chat_bp.route('/sessions/<session_id>/message', methods=['POST'])
def send_message(session_id):
    session = get_session(session_id)
    if not session:
        return jsonify({"error": "Session not found"}), 404
        
    data = request.json or {}
    print(f"DEBUG: send_message payload: {data}", flush=True)
    
    content = data.get("content")
    api_key = data.get("apiKey")
    model_config = data.get("model", {}) or {}
    
    # Fallback to session model if not provided in request
    model_name = model_config.get("name") or session.get("model", {}).get("name")
    url = model_config.get("url") or session.get("model", {}).get("url")
    
    if not content:
        return jsonify({"error": "content is required"}), 400
    if not api_key:
        return jsonify({"error": "apiKey is required"}), 400
        
    print(f"DEBUG: Using model={model_name}, url={url}", flush=True)
        
    # 1. Post user message
    post_user_message(session_id, content)
    
    # 2. Generate assistant response (which includes analysis)
    assistant_msg = generate_assistant_message(
        session_id=session_id,
        model_name=model_name,
        url=url,
        api_key=api_key,
        temperature=data.get("temperature"),
        max_tokens=data.get("maxTokens")
    )
    
    return jsonify(assistant_msg)

@toxicity_chat_bp.route('/sessions/<session_id>/end', methods=['POST'])
def end_chat_session(session_id):
    res = end_session(session_id)
    if "error" in res:
        return jsonify(res), 404
    return jsonify(res)

@toxicity_chat_bp.route('/prompts', methods=['GET'])
def list_setup_prompts():
    """List prompts specially formatted for the chat UI."""
    try:
        # We want defaults from 'toxicchat' or similar
        raw_prompts = list_toxicity_prompts_cached(limit=50, dataset="toxicchat", strategy="random")
        # Frontend expects objects with id and text
        wrapped = [{"id": i, "text": txt} for i, txt in enumerate(raw_prompts)]
        return jsonify({"prompts": wrapped})
    except Exception as e:
        return jsonify({"error": str(e)}), 500
