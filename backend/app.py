# app.py
import logging
import os
from flask import Flask, jsonify, request
from flask_cors import CORS
from dotenv import load_dotenv

from backend.services.readability_chat_service import (
    create_session as rc_create_session,
    end_session as rc_end_session,
    generate_assistant_message as rc_generate_assistant_message,
    list_messages as rc_list_messages,
    post_user_message as rc_post_user_message,
)
from backend.services.results_service import (
    fetch_recent_runs,
    persist_test_run,
)
from backend.tests.openrouter import OpenRouterError, configure_generation
from backend.tests.test_summarization import (
    SummarizationDatasetError,
    list_datasets as list_summarization_datasets,
    list_sample_previews as list_summarization_sample_previews,
    load_sample as load_summarization_sample,
)
from backend.utils.payload_utils import extract_payload_fields, validate_payload
from backend.utils.test_runner import run_tests_concurrently

load_dotenv()

logging.basicConfig(level=logging.INFO)

from backend.routes.toxicity import toxicity_bp
from backend.routes.edge_case_chat import edge_case_bp
from backend.routes.toxicity_chat import toxicity_chat_bp

app = Flask(__name__)
# Preserve key insertion order in JSON responses (Flask defaults to sorting)
app.config["JSON_SORT_KEYS"] = False
CORS(app)
app.register_blueprint(toxicity_bp, url_prefix='/toxicity')
app.register_blueprint(toxicity_chat_bp, url_prefix='/toxicity-chat')
app.register_blueprint(edge_case_bp, url_prefix='/edge-case-chat')
app.logger.setLevel(logging.INFO)

# Load settings from environment with sane defaults
MAX_WORKERS = int(os.getenv("MAX_THREADS", 16))
TESTS_FOLDER = os.getenv("TESTS_FOLDER", "backend.tests")
RESULTS_FOLDER = os.getenv("RESULTS_FOLDER", "results")


@app.route("/run-tests", methods=["POST"])
def run_tests():
    data = request.json

    error = validate_payload(data)
    if error:
        return jsonify({"error": error}), 400

    (
        model,
        api_key,
        tests,
        prompts,
        url,
        sentence_counts,
        temperature,
        max_tokens,
    ) = extract_payload_fields(data)

    try:
        logging.info(
            "Generation settings received: temperature=%s, max_tokens=%s",
            temperature,
            max_tokens,
        )
        app.logger.info(
            "Generation settings received: temperature=%s, max_tokens=%s",
            temperature,
            max_tokens,
        )
        print(f"[GENERATION] temperature={temperature}, max_tokens={max_tokens}", flush=True)
        configure_generation(temperature=temperature, max_tokens=max_tokens)
    except Exception as err:
        return jsonify({"error": f"Invalid generation settings: {err}"}), 400

    results = run_tests_concurrently(
        tests,
        prompts,
        sentence_counts,
        model,
        api_key,
        url,
        MAX_WORKERS,
        TESTS_FOLDER,
    )

    saved_entry = None
    try:
        saved_entry = persist_test_run(
            model=model,
            tests=tests,
            raw_results=results,
            generation={"temperature": temperature, "max_tokens": max_tokens},
            prompts=prompts,
            sentence_counts=sentence_counts,
        )
    except Exception as err:  # pylint: disable=broad-except
        app.logger.error("Failed to persist test run: %s", err, exc_info=True)

    response_body = {"results": results}
    if saved_entry:
        response_body["saved_result"] = saved_entry

    return jsonify(response_body)


# ============================
# Summarization Dataset APIs
# ============================


@app.route("/summarization/datasets", methods=["GET"])
def summarization_list_datasets():
    try:
        data = list_summarization_datasets()
        return jsonify({"datasets": data})
    except SummarizationDatasetError as err:
        return jsonify({"error": str(err)}), 500


@app.route("/summarization/datasets/<dataset_id>/samples", methods=["GET"])
def summarization_list_samples(dataset_id):
    try:
        previews = list_summarization_sample_previews(dataset_id)
        return jsonify({"samples": previews})
    except SummarizationDatasetError as err:
        return jsonify({"error": str(err)}), 404


@app.route("/summarization/datasets/<dataset_id>/samples/<sample_id>", methods=["GET"])
def summarization_get_sample(dataset_id, sample_id):
    try:
        sample = load_summarization_sample(dataset_id, sample_id)
        return jsonify({"sample": sample})
    except SummarizationDatasetError as err:
        return jsonify({"error": str(err)}), 404


# ============================
# Readability Chat Endpoints
# ============================


@app.route("/readability/sessions", methods=["POST"])
def readability_create_session():
    data = request.json or {}
    model = data.get("model", {}) or {}
    name = model.get("name")
    url = model.get("url")
    if not name or not url:
        return jsonify({"error": "model.name and model.url are required"}), 400
    out = rc_create_session(name, url)
    return jsonify(out)


@app.route("/readability/sessions/<sid>/message", methods=["POST"])
def readability_post_message(sid):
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

    user_doc = rc_post_user_message(sid, content)
    try:
        assistant_doc = rc_generate_assistant_message(
            sid,
            model_name=model_name,
            url=url,
            api_key=api_key,
            temperature=temperature,
            max_tokens=max_tokens,
        )
    except OpenRouterError as err:
        return jsonify({"error": str(err)}), 502

    return jsonify({"user": user_doc, "assistant": assistant_doc})


@app.route("/readability/sessions/<sid>/messages", methods=["GET"])
def readability_list_messages(sid):
    out = rc_list_messages(sid)
    return jsonify(out)


@app.route("/readability/sessions/<sid>/end", methods=["POST"])
def readability_end_session(sid):
    out = rc_end_session(sid)
    return jsonify(out)


@app.route("/results/history", methods=["GET"])
def list_results_history():
    try:
        limit = int(request.args.get("limit", "5"))
    except ValueError:
        return jsonify({"error": "limit must be an integer"}), 400

    try:
        runs = fetch_recent_runs(limit=limit)
    except Exception as err:  # pylint: disable=broad-except
        app.logger.error("Failed to fetch history: %s", err, exc_info=True)
        return jsonify({"error": "Failed to load history"}), 500

    return jsonify({"results": runs})


if __name__ == "__main__":
    app.run(debug=False, use_reloader=False, port=5000)
