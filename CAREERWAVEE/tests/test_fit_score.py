"""
Unit tests for Career Fit Score service (services/career_fit_score.py)
"""

import sys
from pathlib import Path

API_DIR = Path(__file__).resolve().parent.parent / "CW" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

import pytest
from services.career_fit_score import get_fit_scorer


def test_compute_academic_fit_range():
    """Verify compute_academic_fit returns score bounded between 0 and 100."""
    scorer = get_fit_scorer()
    res = scorer.compute_academic_fit(marks=85, subject_preference="science", learning_speed="fast")
    assert isinstance(res, dict)
    assert "score" in res
    assert 0 <= res["score"] <= 100


def test_generate_career_fit_report_structure():
    """Verify generate_career_fit_report returns comprehensive report structure."""
    scorer = get_fit_scorer()
    student_data = {
        "marks": 85,
        "subject_preference": "science",
        "learning_speed": "fast",
        "technical_skills": {"programming": 8},
        "soft_skills": {"communication": 7},
        "interests": ["coding", "AI"],
        "exploration_depth": 80,
        "consistency_score": 85,
        "logical_score": 8,
        "creative_score": 7,
        "analytical_score": 9,
    }
    report = scorer.generate_career_fit_report(student_data, "Data Scientist")
    assert isinstance(report, dict)
    assert report["career"] == "Data Scientist"
    assert "career_fit" in report
    assert "overall_score" in report["career_fit"]
