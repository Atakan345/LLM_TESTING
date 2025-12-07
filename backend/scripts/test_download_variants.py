
from datasets import load_dataset

def test_config(split, streaming):
    print(f"\n--- Testing split='{split}', streaming={streaming} ---")
    try:
        # Load slightly more to find matches
        ds = load_dataset("lmsys/toxic-chat", "toxicchat0124", split=split, streaming=streaming)
        
        matches = 0
        for row in ds:
            if row.get("jailbreaking") == 1:
                prompt = row.get("user_input", "")
                print(f"Match {matches}: Length={len(prompt)}")
                if len(prompt) == 1536:
                    print(f"⚠️  Exactly 1536 chars! End: ...{prompt[-30:]}")
                
                matches += 1
                if matches >= 3: break
                
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    # Test 1: Streaming
    test_config("test", True)
    
    # Test 2: Non-streaming (load full)
    # Note: ToxicChat is small (~10k rows), should be fine to load in memory
    test_config("test", False) 
