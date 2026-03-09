"""Test script to verify API response format"""
import requests
import json
import time

# Test health endpoint
print("=== Testing /health ===")
r = requests.get('http://127.0.0.1:8000/health', timeout=5)
print(r.json())

print("\n=== Testing /ask (simple query) ===")
# Use a simple question
payload = {"question": "What is the total number of customers?"}
print(f"Sending: {payload}")

try:
    r = requests.post('http://127.0.0.1:8000/ask', json=payload, timeout=120)
    response = r.json()
    print(json.dumps(response, indent=2))
    
    # Check if pdf_text is in the response
    if 'pdf_text' in response:
        print("\n✓ pdf_text field is present in response")
        if response['pdf_text']:
            print(f"  PDF text length: {len(response['pdf_text'])} chars")
        else:
            print("  PDF text is empty (no extraction)")
    else:
        print("\n✗ pdf_text field is MISSING from response")
        
except Exception as e:
    print(f"Error: {e}")

