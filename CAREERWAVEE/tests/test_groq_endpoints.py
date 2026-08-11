"""
Example usage of the new Groq-powered dynamic recommendations
"""

import requests
import json

BASE_URL = "http://localhost:5050"

# Example 1: Get dynamic recommendations
print("=" * 60)
print("EXAMPLE 1: Dynamic AI Recommendations")
print("=" * 60)

student_data = {
    "answers": [4, 5, 4, 5, 3],  # 5 quiz scores
    "marks10": "92%",
    "marks12": "88%",
    "skills": "Python, Data Analysis, Problem Solving",
    "interests": "AI, Machine Learning, Data Science",
    "achievements": "Science Fair Winner, Coding Competition Prize"
}

try:
    response = requests.post(
        f"{BASE_URL}/recommend/dynamic",
        json=student_data,
        headers={"Content-Type": "application/json"}
    )
    print("\nResponse:")
    result = response.json()
    print(json.dumps(result, indent=2))
except Exception as e:
    print(f"Error: {e}")

# Example 2: Ask career counselor a question
print("\n" + "=" * 60)
print("EXAMPLE 2: Career Counselor Chat")
print("=" * 60)

counselor_data = {
    "question": "I'm interested in AI but not sure if I should do engineering or computer science. What's the difference in career paths?",
    "student_context": {
        "predicted_career": "Data Scientist",
        "skills": "Python, Mathematics",
        "interests": "AI, Machine Learning"
    }
}

try:
    response = requests.post(
        f"{BASE_URL}/counselor/ask",
        json=counselor_data,
        headers={"Content-Type": "application/json"}
    )
    print("\nResponse:")
    result = response.json()
    print(result.get('answer', 'No response'))
except Exception as e:
    print(f"Error: {e}")

# Example 3: Get detailed career insights
print("\n" + "=" * 60)
print("EXAMPLE 3: Career Insights")
print("=" * 60)

try:
    response = requests.get(f"{BASE_URL}/career/insights/Data Scientist")
    print("\nResponse:")
    result = response.json()
    print(result.get('insights', 'No insights found'))
except Exception as e:
    print(f"Error: {e}")

print("\n" + "=" * 60)
print("All examples completed!")
print("=" * 60)
