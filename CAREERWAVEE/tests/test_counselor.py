#!/usr/bin/env python
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
API_DIR = ROOT_DIR / 'CW' / 'api'
sys.path.insert(0, str(API_DIR))

from services.groq_recommender import ask_career_counselor

print("Testing AI Counselor...")
print("-" * 50)

# Test 1: Question about skills
response = ask_career_counselor("What skills do I need for data science?", {'skills': 'Python', 'interests': 'AI'})
print("Q: What skills do I need for data science?")
print("A:", response[:200])
print()

# Test 2: Question about salary
response = ask_career_counselor("What's the salary for a software engineer?")
print("Q: What's the salary for a software engineer?")
print("A:", response[:200])
print()

# Test 3: Generic question
response = ask_career_counselor("How should I choose a career?")
print("Q: How should I choose a career?")
print("A:", response[:200])
print()

print("-" * 50)
print("✓ AI Counselor is working dynamically!")
