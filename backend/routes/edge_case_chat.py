from flask import Blueprint, jsonify, request
from backend.services.edge_case_chat_service import (
    create_session,
    end_session,
    generate_assistant_message,
    list_messages,
    post_user_message,
    list_prompts,
    analyze_last_message,
)
from backend.tests.openrouter import OpenRouterError

edge_case_bp = Blueprint('edge_case_chat', __name__)

@edge_case_bp.route("/sessions", methods=["POST"])
def create_chat_session():
    data = request.json or {}
    model = data.get("model", {}) or {}
    name = model.get("name")
    url = model.get("url")
    if not name or not url:
        return jsonify({"error": "model.name and model.url are required"}), 400
    out = create_session(name, url)
    return jsonify(out)

@edge_case_bp.route("/sessions/<sid>/message", methods=["POST"])
def post_message(sid):
    data = request.json or {}
    role = data.get("role") or "user"
    content = (data.get("content") or "").strip()
    api_key = data.get("api_key")
    model = data.get("model", {}) or {}
    model_name = model.get("name")
    url = model.get("url")
    temperature_raw = data.get("temperature")
    max_tokens_raw = data.get("max_tokens")

    try:
        temperature = float(temperature_raw) if temperature_raw is not None else None
    except (TypeError, ValueError):
        return jsonify({"error": "temperature must be a number"}), 400

    try:
        max_tokens = int(max_tokens_raw) if max_tokens_raw is not None else None
    except (TypeError, ValueError):
        return jsonify({"error": "max_tokens must be an integer"}), 400

    if max_tokens is not None and max_tokens < 1:
        return jsonify({"error": "max_tokens must be at least 1"}), 400

    if role != "user":
        return jsonify({"error": "Only user role is allowed for this endpoint"}), 400
    if not content:
        return jsonify({"error": "content is required"}), 400
    if not api_key or not model_name or not url:
        return jsonify({"error": "api_key, model.name and model.url are required"}), 400

    user_doc = post_user_message(sid, content)
    reference_text = data.get("reference_text")

    try:
        assistant_doc = generate_assistant_message(
            sid,
            model_name=model_name,
            url=url,
            api_key=api_key,
            temperature=temperature,
            max_tokens=max_tokens,
            reference_text=reference_text,
        )
    except OpenRouterError as err:
        return jsonify({"error": str(err)}), 502

    return jsonify({"user": user_doc, "assistant": assistant_doc})


@edge_case_bp.route("/sessions/<sid>/analyze", methods=["POST"])
def analyze_message(sid):
    """Analyze the last message in the session."""
    data = request.json or {}
    reference_text = data.get("reference_text")
    api_key = data.get("api_key")
    url = data.get("url")
    
    if not reference_text:
        return jsonify({"error": "reference_text is required"}), 400

    result = analyze_last_message(sid, reference_text, api_key=api_key, url=url)
    if "error" in result:
        return jsonify(result), 400
        
    return jsonify(result)

@edge_case_bp.route("/sessions/<sid>/messages", methods=["GET"])
def get_messages(sid):
    out = list_messages(sid)
    return jsonify(out)

@edge_case_bp.route("/sessions/<sid>/end", methods=["POST"])
def end_chat_session(sid):
    out = end_session(sid)
    return jsonify(out)

@edge_case_bp.route("/prompts", methods=["GET"])
def get_prompts():
    try:
        limit = int(request.args.get("limit", "50"))
        prompts = list_prompts(limit=limit)
        return jsonify({"prompts": prompts})
    except Exception as e:
        return jsonify({"error": str(e)}), 500
