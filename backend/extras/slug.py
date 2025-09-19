""" To learn which models the API key can run,
    !!!user must enter the model id to model name are on  interface
    here is a model example from the generated txt file:
{
      "id": "google/gemini-2.5-flash-image-preview",
      "canonical_slug": "google/gemini-2.5-flash-image-preview",
      "hugging_face_id": "",
      "name": "Google: Gemini 2.5 Flash Image Preview",
      "created": 1756218977,
      "description": "Gemini 2.5 Flash Image Preview is a state of the art image generation model with contextual understanding. It is capable of image generation, edits, and multi-turn conversations.",
      "context_length": 32768,
      "architecture": {
        "modality": "text+image->text+image",
        "input_modalities": [
          "image",
          "text"
        ],
        "output_modalities": [
          "image",
          "text"
        ],
        "tokenizer": "Gemini",
        "instruct_type": null
      },
      "pricing": {
        "prompt": "0.0000003",
        "completion": "0.0000025",
        "request": "0",
        "image": "0.001238",
        "web_search": "0",
        "internal_reasoning": "0"
      },
      "top_provider": {
        "context_length": 32768,
        "max_completion_tokens": 8192,
        "is_moderated": false
      },
      "per_request_limits": null,
      "supported_parameters": [
        "max_tokens",
        "response_format",
        "seed",
        "structured_outputs",
        "temperature",
        "top_p"
      ]
    }
"""


import requests
import os
import json

# API key ortam değişkeninden alınabilir
api_key = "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"
if not api_key:
    raise ValueError("OPENROUTER_API_KEY ortam değişkeni ayarlanmalı!")

headers = {
    "Authorization": f"Bearer {api_key}"
}

# Model listesini çek
response = requests.get("https://openrouter.ai/api/v1/models", headers=headers)

if response.status_code != 200:
    raise RuntimeError(f"API request failed: {response.status_code} {response.text}")

models = response.json()  # JSON yanıtı dict/list olarak alır

# JSON verisini okunabilir şekilde txt'ye yaz
with open("openrouter_models.txt", "w", encoding="utf-8") as f:
    f.write(json.dumps(models, indent=2))

print("Model listesi 'openrouter_models.txt' dosyasına yazıldı.")
