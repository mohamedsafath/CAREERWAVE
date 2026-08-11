#!/usr/bin/env python
"""
Career Fit ML Model Test
Tests the Random Forest model for career recommendations
"""

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
API_DIR = ROOT_DIR / 'CW' / 'api'
sys.path.insert(0, str(API_DIR))

from services.ml_recommender import predict_role

print("=" * 70)
print("CAREER FIT ML MODEL - PREDICTION TEST")
print("=" * 70)

# Test with different answer combinations for the 5 survey questions
# Questions: Math Score, Science Score, Computer Score, Problem-Solving, Creativity
test_cases = [
    ([5, 5, 5, 5, 5], "Excellent across all dimensions"),
    ([1, 1, 1, 1, 1], "Struggling across all dimensions"),
    ([5, 5, 1, 1, 1], "High STEM (Math/Science), Low Tech/Creative"),
    ([1, 1, 5, 5, 5], "Low STEM, High Tech/Problem-Solving/Creative"),
    ([3, 3, 3, 3, 3], "Average across all dimensions"),
    ([4, 4, 4, 4, 4], "Above average across all dimensions"),
    ([2, 2, 2, 2, 2], "Below average across all dimensions"),
    ([5, 3, 5, 4, 2], "Strong Math & Computer, Weak Creativity"),
    ([3, 5, 3, 5, 5], "Strong Science, Problem-Solving & Creativity"),
]

print("\nTesting Career Fit Predictions:")
print("-" * 70)

for answers, description in test_cases:
    result = predict_role(answers)
    print(f"\nInput Scores: {answers}")
    print(f"Profile: {description}")
    print(f"Recommended Career: {result}")

print("\n" + "=" * 70)
print("TEST COMPLETE")
print("=" * 70)

print("""
MODEL INFO:
- Model Type: Random Forest Classifier
- Features: 5 survey questions
  1. Mathematics Score (1-5)
  2. Science Score (1-5)
  3. Computer Score (1-5)
  4. Problem-Solving Score (1-5)
  5. Creativity Score (1-5)
- Target: Career recommendation (23 supported careers)
- Training Data: 100,000 student profiles
- Model File: services/career_model.pkl
- Encoder File: services/career_encoder.pkl

SUPPORTED CAREERS:
Teacher, Doctor, Engineer, Journalist, Designer, Accountant, Business,
Social Worker, Artist, Media, Graphic Designer, Lawyer, Pharmacist,
Civil Servant, Admin, Farmer, Sports Coach, IT Professional, Nurse,
Chef, Software Engineer, Data Scientist, Marketing Manager
""")
