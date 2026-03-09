import requests
import json

try:
    response = requests.post(
        'http://127.0.0.1:8000/ask',
        json={'question': 'Count customers'},
        timeout=60
    )
    with open('test_result.txt', 'w') as f:
        f.write(f"Status: {response.status_code}\n")
        f.write(f"Response: {response.text}\n")
except Exception as e:
    with open('test_result.txt', 'w') as f:
        f.write(f"Error: {str(e)}\n")

