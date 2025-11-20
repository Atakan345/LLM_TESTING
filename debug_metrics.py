
import sys
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

print("--- Checking Imports ---")
try:
    from bert_score import score as bert_score
    print("✅ bert_score imported successfully")
except ImportError as e:
    print(f"❌ bert_score import failed: {e}")
    bert_score = None

try:
    from comet import download_model, load_from_checkpoint
    print("✅ comet imported successfully")
except ImportError as e:
    print(f"❌ comet import failed: {e}")

print("\n--- Checking Backend Module ---")
try:
    from backend.tests.test_translation import bert_score as ts_bert_score
    from backend.tests.test_translation import comet_model as ts_comet_model
    print(f"test_translation.bert_score is: {ts_bert_score}")
    print(f"test_translation.comet_model is: {ts_comet_model}")
except Exception as e:
    print(f"❌ Failed to inspect backend module: {e}")

print("\n--- Running Dummy Calculation ---")
cands = ["The cat is on the mat."]
refs = ["The cat is on the mat."]
srcs = ["Die Katze ist auf der Matte."]

if bert_score:
    try:
        print("Calculating BERTScore...")
        P, R, F1 = bert_score(cands, refs, lang="en", verbose=False)
        print(f"✅ BERTScore F1: {F1.mean().item()}")
    except Exception as e:
        print(f"❌ BERTScore calculation failed: {e}")
else:
    print("Skipping BERTScore (not imported)")

# Note: COMET model loading might take time or fail if not downloaded
# We won't try to load the full model here to avoid hanging, just checking import was enough for now
# unless the user wants us to try.
