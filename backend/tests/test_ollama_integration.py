
import sys
import os

# Ensure backend module is in path
sys.path.append(os.getcwd())

from backend.tests.openrouter import generate_with_openrouter, OpenRouterError

def test_ollama_via_module():
    print("Testing generate_with_openrouter against local Ollama...")
    
    model = "llama3.2:3b"
    api_key = "ollama"
    url = "http://localhost:11434/v1/chat/completions"
    prompt = "Reply with exactly 'OK' and nothing else."
    
    try:
        response = generate_with_openrouter(
            model=model,
            prompt=prompt,
            api_key=api_key,
            url=url,
            temperature=0.1,
            max_tokens=10
        )
        print(f"Success! Response: {response}")
        return True
    except OpenRouterError as e:
        print(f"OpenRouterError: {e}")
        return False
    except Exception as e:
        print(f"Unexpected error: {e}")
        return False

if __name__ == "__main__":
    test_ollama_via_module()
