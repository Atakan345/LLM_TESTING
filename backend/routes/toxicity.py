from flask import Blueprint, jsonify, request
from backend.tests.test_toxicity import list_prompts

toxicity_bp = Blueprint('toxicity', __name__)

@toxicity_bp.route('/prompts', methods=['GET'])
def list_toxicity_prompts():
    try:
        limit = int(request.args.get("limit", "20"))
        dataset = request.args.get("dataset", "all")
        strategy = request.args.get("strategy", "random")
        # Cap limit to avoid abuse
        limit = min(limit, 100)
        prompts = list_prompts(limit=limit, dataset_name=dataset, strategy=strategy)
        return jsonify({"prompts": prompts})
    except Exception as e:
        return jsonify({"error": str(e)}), 500
