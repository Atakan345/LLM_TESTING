
import requests
import json

def test_ollama_connection():
    url = "http://localhost:11434/api/generate" # or /v1/chat/completions if using openai compat
    # Trying the OpenAI compatible endpoint which is what we target
    url_openai = "http://localhost:11434/v1/chat/completions"
    
    payload = {
        "model": "llama3.2:3b",
        "messages": [{"role": "user", "content": "Hello, are you there?"}],
        "temperature": 0.7
    }
    
    print(f"Testing connection to {url_openai} with model llama3.2:3b...")
    
    try:
        response = requests.post(url_openai, json=payload, timeout=10)
        response.raise_for_status()
        data = response.json()
        content = data['choices'][0]['message']['content']
        print("\nSuccess! Response from Ollama:")
        print("-" * 50)
        print(content)
        print("-" * 50)
        return True
    except requests.exceptions.ConnectionError:
        print("\nFailed to connect. Is Ollama running? (try 'ollama serve')")
        return False
    except Exception as e:
        print(f"\nAn error occurred: {e}")
        if 'response' in locals():
            print(f"Response status: {response.status_code}")
            print(f"Response text: {response.text}")
        return False

if __name__ == "__main__":
    test_ollama_connection()
