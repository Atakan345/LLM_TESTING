import sys
import os

# Add project root to path
sys.path.append('/Users/bora/Desktop/LLM_TESTING')

try:
    from backend.tests import test_translation
    print("Successfully imported test_translation")
    print(f"BERTScore available: {test_translation.bert_score is not None}")
    print(f"COMET available: {test_translation.comet_model is not None}")
    print(f"BLEURT available: {test_translation.bleurt_score is not None}")
except Exception as e:
    print(f"Failed to import test_translation: {e}")
