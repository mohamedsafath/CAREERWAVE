#!/usr/bin/env python
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
API_DIR = ROOT_DIR / 'CW' / 'api'
sys.path.insert(0, str(API_DIR))

from app import app

print("Testing AI Counselor Endpoint...")
print("-" * 60)

with app.test_client() as client:
    # Test the ask-question endpoint
    response = client.post('/counselor/ask-question', 
        json={
            'question': 'What career should I pursue?',
            'context': {'skills': 'Python', 'interests': 'AI'}
        })
    
    print(f"Status Code: {response.status_code}")
    print(f"Response: {response.json}")
    print()
    
    if response.status_code == 200:
        data = response.json
        if 'success' in data and data['success']:
            print("✓ Endpoint working correctly")
            print(f"Question: {data.get('question')}")
            print(f"Answer: {data.get('answer')[:100]}...")
        else:
            print("✗ Response format incorrect")
    else:
        print("✗ Endpoint error")
        print(response.data)

print("-" * 60)
