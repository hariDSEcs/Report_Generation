"""Quick test script"""
import requests
import json
import time

print("Testing /health...")
r = requests.get('http://127.0.0.1:8000/health', timeout=5)
print(f"Health: {r.json()}")

print("\nTesting /ask...")
start = time.time()
try:
    r = requests.post('http://127.0.0.1:8000/ask', json={'question': 'count customers'}, timeout=45)
    elapsed = time.time() - start
    print(f"Response time: {elapsed:.2f}s")
    print(f"Status: {r.status_code}")
    print(f"Response: {json.dumps(r.json(), indent=2)}")
except Exception as e:
    elapsed = time.time() - start
    print(f"Error after {elapsed:.2f}s: {e}")

