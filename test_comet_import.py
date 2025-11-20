#!/usr/bin/env python3

import sys
import traceback

print("=== Testing COMET Import ===")
print(f"Python version: {sys.version}")
print(f"Python executable: {sys.executable}")

try:
    import comet
    print(f"✅ 'comet' module imported successfully")
    print(f"   Location: {comet.__file__}")
    print(f"   Version: {comet.__version__ if hasattr(comet, '__version__') else 'Unknown'}")
except ImportError as e:
    print(f"❌ Failed to import 'comet' module")
    print(f"   Error: {e}")
    traceback.print_exc()

print("\n=== Testing unbabel-comet Functions ===")
try:
    from comet import download_model, load_from_checkpoint
    print(f"✅ 'download_model' and 'load_from_checkpoint' imported successfully")
except ImportError as e:
    print(f"❌ Failed to import functions from comet")
    print(f"   Error: {e}")
    traceback.print_exc()

print("\n=== Installed Packages ===")
import subprocess
result = subprocess.run([sys.executable, "-m", "pip", "list", "|", "grep", "-i", "comet"], 
                       shell=True, capture_output=True, text=True)
print(result.stdout)
