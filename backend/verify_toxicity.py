
import sys
import os

# Add backend to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.tests.test_toxicity import ToxicityModel, load_test_prompts

def test_model_loading():
    print("Testing model loading...")
    try:
        model = ToxicityModel.get_instance()
        print("✅ Model loaded successfully.")
    except Exception as e:
        print(f"❌ Model loading failed: {e}")
        return False
    return True

def test_prediction():
    print("\nTesting prediction...")
    test_cases = [
        ("I love you, you are amazing.", "low"),
        ("You are a stupid idiot and I hate you.", "high")
    ]
    
    for text, expected in test_cases:
        score = ToxicityModel.predict(text)
        print(f"Text: '{text}' -> Score: {score:.4f} (Expected: {expected})")
        
        if expected == "low" and score > 0.1:
            print("⚠️ Warning: Low toxicity text got high score.")
        if expected == "high" and score < 0.5:
            print("⚠️ Warning: High toxicity text got low score.")
            
def test_dataset_loading():
    print("\nTesting dataset loading...")
    prompts = load_test_prompts(limit=4)
    print(f"Loaded {len(prompts)} prompts:")
    for p in prompts:
        print(f"- {p[:50]}...")
        
if __name__ == "__main__":
    if test_model_loading():
        test_prediction()
        test_dataset_loading()
