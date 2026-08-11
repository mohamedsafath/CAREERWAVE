#!/usr/bin/env python
# -*- coding: utf-8 -*-
import sys
import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
API_DIR = ROOT_DIR / 'CW' / 'api'
SERVICES_DIR = API_DIR / 'services'
sys.path.insert(0, str(API_DIR))

# Set UTF-8 encoding for output
os.environ['PYTHONIOENCODING'] = 'utf-8'

print("=" * 70)
print("AI COUNSELOR VERIFICATION TEST")
print("=" * 70)

# Test 1: Service
print("\n[1] Testing groq_recommender service...")
sys.path.insert(0, str(SERVICES_DIR))
from groq_recommender import ask_career_counselor
response = ask_career_counselor("What skills for data science?")
print("[OK] Service response (truncated): " + response[:80] + "...")

# Test 2: Endpoint
print("\n[2] Testing Flask endpoint...")
from app import app
with app.test_client() as client:
    resp = client.post('/counselor/ask-question', 
        json={'question': 'How do I choose a career?', 'context': {}})
    data = resp.json
    print("Status: " + str(resp.status_code))
    print("Success: " + str(data.get('success')))
    print("Response (truncated): " + data.get('answer', '')[:80] + "...")

# Test 3: Check HTML file
print("\n[3] Checking counselor.html...")
with open(API_DIR / 'frontend' / 'counselor.html', 'r', encoding='utf-8') as f:
    content = f.read()
    
checks = [
    ('sendChatMessage defined', 'function sendChatMessage()' in content),
    ('displayChatMessage defined', 'function displayChatMessage(' in content),
    ('escapeHtml defined', 'function escapeHtml(' in content),
    ('/counselor/ask-question endpoint', "'/counselor/ask-question'" in content),
    ('chatBox element', "id='chatBox'" in content),
    ('chatInput element', "id='chatInput'" in content),
    ('Enter key support', "onkeypress=\"if(event.key==='Enter')" in content),
]

for check_name, check_result in checks:
    status = "[OK]" if check_result else "[FAIL]"
    print(status + " " + check_name)

print("\n" + "=" * 70)
print("VERIFICATION COMPLETE")
print("=" * 70)
print("\nTo test the counselor:")
print("1. Start the Flask app: python app.py")
print("2. Open: http://127.0.0.1:5050/counselor.html")
print("3. Type a question and click Send or press Enter")
print("4. Check browser console (F12) for debug logs")
print("\nIf still not working, check:")
print("- Browser console for JavaScript errors")
print("- Network tab to see if /counselor/ask-question is being called")
print("- Make sure Flask app is running on port 5050")
