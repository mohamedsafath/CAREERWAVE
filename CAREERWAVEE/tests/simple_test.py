"""
Simple test of the career recommendation API
"""
import requests
import json
import time

BASE_URL = "http://127.0.0.1:5050"

print("Testing Career Recommendation System\n")

# Test data
student1 = {
    "answers": [5, 5, 5, 5, 3],
    "marks10": "95%",
    "marks12": "92%",
    "skills": "Python, Math, Problem Solving",
    "interests": "Machine Learning, AI",
    "achievements": "Science Olympiad Winner"
}

print("TEST 1: Student with High Math/Science/Computer Scores")
print("-" * 60)
print("Sending request to /recommend/dynamic...")

try:
    response = requests.post(f"{BASE_URL}/recommend/dynamic", json=student1, timeout=15)
    print(f"Status Code: {response.status_code}")
    
    if response.status_code == 200:
        result = response.json()
        if 'error' in result:
            print(f"ERROR: {result['error']}")
        elif 'success' in result:
            if result['success']:
                print(f"Predicted Career: {result['predicted_career']}")
                print("\nAI Generated Recommendations (first 300 chars):")
                print(result['dynamic_recommendations'][:300])
                print("...[continued]")
            else:
                print(f"Failed: {result.get('error', 'Unknown error')}")
    else:
        print(f"Error: {response.text}")
except Exception as e:
    print(f"Exception: {e}")

print("\n" + "=" * 60)
print("TEST 2: Different Student Profile (Creative)")
print("-" * 60)

student2 = {
    "answers": [2, 3, 2, 1, 5],
    "marks10": "70%",
    "marks12": "75%",
    "skills": "Art, Design, Creativity",
    "interests": "Graphics, Design",
    "achievements": "Art Winner"
}

print("Sending request...")
try:
    response = requests.post(f"{BASE_URL}/recommend/dynamic", json=student2, timeout=15)
    if response.status_code == 200:
        result = response.json()
        if 'success' in result and result['success']:
            print(f"Predicted Career: {result['predicted_career']}")
            print("NOTE: This should be different from Test 1")
        else:
            print(f"Error: {result.get('error', 'Unknown')}")
    else:
        print(f"Status Code Error: {response.status_code}")
except Exception as e:
    print(f"Exception: {e}")

print("\nDone!")
