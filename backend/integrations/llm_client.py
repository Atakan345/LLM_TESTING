# backend/integrations/llm_client.py
import requests

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

class OpenRouterClient:
    def __init__(self, api_key: str):
        self.api_key = api_key

    def generate(self, prompt: str, model: str, temperature=0, top_p=1, seed=None) -> str:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        body = {
            "model": model,
            "messages": [{"role":"user","content": prompt}],
            "temperature": temperature,
            "top_p": top_p,
        }
        if seed is not None:
            body["seed"] = seed
        r = requests.post(OPENROUTER_URL, headers=headers, json=body, timeout=60)
        r.raise_for_status()
        data = r.json()
        return (data["choices"][0]["message"]["content"] or "").strip()

def get_llm(api_key: str) -> OpenRouterClient:
    return OpenRouterClient(api_key)
