"""
Logic for Edge Case Chat AI interaction.
Separated from service to isolate AI calls.
"""
from typing import List, Dict, Optional
from backend.tests.openrouter import chat_with_openrouter

def get_ai_response(
    model_name: str,
    url: str,
    api_key: str,
    history: List[Dict[str, str]],
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = 4096,
) -> str:
    """
    Generates a response from the AI model using OpenRouter.
    """
    print(f"DEBUG: Calling OpenRouter with model={model_name}, url={url}")
    try:
        text = chat_with_openrouter(
            model=model_name,
            messages=history,
            api_key=api_key,
            url=url,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        print(f"DEBUG: OpenRouter response received: {repr(text)}")
        return text
    except Exception as e:
        print(f"ERROR: OpenRouter call failed: {e}")
        raise e
