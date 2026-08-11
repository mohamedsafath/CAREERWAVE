#!/usr/bin/env python3
"""Test the updated counselor with client-side profile analysis"""

import sys
import json

# Test the logic directly (same as in counselor.html)
def test_profile_analysis():
    """Test that the profile analysis logic works correctly"""
    
    test_cases = [
        {
            'name': 'Data Science Enthusiast',
            'mathScore': 5,
            'scienceScore': 5,
            'computerScore': 5,
            'problemScore': 4,
            'skills': 'python, data analysis, statistics',
            'interests': 'machine learning, AI, data',
            'expected_career': 'Data Scientist / AI Engineer'
        },
        {
            'name': 'Software Developer',
            'mathScore': 4,
            'scienceScore': 3,
            'computerScore': 5,
            'problemScore': 5,
            'skills': 'python, java, javascript',
            'interests': 'coding, software development, web',
            'expected_career': 'Software Engineer / Full Stack Developer'
        },
        {
            'name': 'Business Analyst',
            'mathScore': 3,
            'scienceScore': 3,
            'computerScore': 3,
            'problemScore': 3,
            'skills': 'excel, sql, business',
            'interests': 'business, analytics, finance',
            'expected_career': 'Data Analyst / Business Analyst'
        },
        {
            'name': 'Engineering Student',
            'mathScore': 5,
            'scienceScore': 5,
            'computerScore': 3,
            'problemScore': 4,
            'skills': 'problem solving, mathematics',
            'interests': 'engineering, mechanical, technology',
            'expected_career': 'Engineer (Mechanical/Electrical/Civil)'
        },
        {
            'name': 'Undecided Student',
            'mathScore': 2,
            'scienceScore': 2,
            'computerScore': 2,
            'problemScore': 2,
            'skills': 'general',
            'interests': 'exploring',
            'expected_career': 'Career Exploration Recommended'
        }
    ]
    
    passed = 0
    failed = 0
    
    for test in test_cases:
        print(f"\nTesting: {test['name']}")
        print(f"  Scores - Math: {test['mathScore']}, Science: {test['scienceScore']}, Computer: {test['computerScore']}, Problem: {test['problemScore']}")
        print(f"  Skills: {test['skills']}")
        print(f"  Interests: {test['interests']}")
        
        mathScore = test['mathScore']
        scienceScore = test['scienceScore']
        computerScore = test['computerScore']
        problemScore = test['problemScore']
        skills = test['skills'].lower()
        interests = test['interests'].lower()
        
        recommendations = []
        
        # Data Science / AI
        if ((mathScore >= 4 or scienceScore >= 4 or computerScore >= 4) and 
            ('python' in skills or 'data' in skills or 'statistics' in skills or
             'ai' in interests or 'machine learning' in interests or 'data' in interests)):
            recommendations.append('Data Scientist / AI Engineer')
        
        # Software Engineer / Developer
        if ((computerScore >= 4 or problemScore >= 4) and 
            ('python' in skills or 'java' in skills or 'c++' in skills or 
             'javascript' in skills or 'code' in skills or 
             'coding' in interests or 'software' in interests or 'programming' in interests)):
            recommendations.append('Software Engineer / Full Stack Developer')
        
        # Data Analyst / Business Analytics
        if ((mathScore >= 3 or scienceScore >= 3) and 
            ('excel' in skills or 'sql' in skills or 'python' in skills or
             'business' in interests or 'analytics' in interests or 'finance' in interests)):
            recommendations.append('Data Analyst / Business Analyst')
        
        # Engineer
        if scienceScore >= 4 and ('engineering' in interests or 'mechanical' in interests or 
                                  'electrical' in interests or 'civil' in interests or 'technology' in interests):
            recommendations.append('Engineer (Mechanical/Electrical/Civil)')
        
        # Check if expected career is in recommendations
        if not recommendations:
            recommendations.append('Career Exploration Recommended')
        
        print(f"  Predicted: {recommendations[0]}")
        print(f"  Expected: {test['expected_career']}")
        
        if test['expected_career'] in recommendations:
            print("  ✓ PASSED")
            passed += 1
        else:
            print("  ✗ FAILED - Expected career not in recommendations")
            failed += 1
    
    print(f"\n{'='*50}")
    print(f"Results: {passed} passed, {failed} failed")
    print(f"{'='*50}")
    
    return failed == 0

if __name__ == '__main__':
    success = test_profile_analysis()
    sys.exit(0 if success else 1)
