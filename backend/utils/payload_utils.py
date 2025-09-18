# backend/utils/payload_utils.py
def validate_payload(data: dict) -> str | None:
    #Payload içinde gerekli alanlar var mı kontrol eder
    required_fields = ['model', 'api_key', 'tests', 'prompts', 'url']
    for field in required_fields:
        if field not in data:
            return f'{field} is required'
    return None

def extract_payload_fields(data: dict):
    #Payload'dan gerekli alanları tek satırda çıkarır
    model = data['model']
    api_key = data['api_key']
    tests = data['tests']
    prompts = data['prompts']
    url = data['url']
    sentence_counts = data.get('sentence_counts', {})  # Optional field
    return model, api_key, tests, prompts, url, sentence_counts
