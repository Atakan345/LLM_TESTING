import sys
sys.path.append('/Users/bora/Desktop/LLM_TESTING')

try:
    from comet import download_model, load_from_checkpoint
    print("COMET imported successfully")
except Exception as e:
    print(f"COMET import failed: {e}")

try:
    import unbabel_comet
    print(f"unbabel_comet package found: {unbabel_comet.__file__}")
except ImportError:
    print("unbabel_comet package not found")
