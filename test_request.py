import requests
import json

try:
    response = requests.post(
        'http://127.0.0.1:8000/ask',
        json={'question': 'Count customers'},
        timeout=60
    )
    print(f"Status: {response.status_code}")
    print(f"Response: {response.text}")
except Exception as e:
    print(f"Error: {e}")

