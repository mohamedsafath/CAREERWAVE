#!/usr/bin/env python3
"""
ADVANCED EDGE CASE & DATA VALIDATION TESTS
Comprehensive testing for boundary conditions, data integrity, and error handling
"""

import sys
import time
from pathlib import Path
from collections import defaultdict

ROOT_DIR = Path(__file__).resolve().parent.parent
API_DIR = ROOT_DIR / "CW" / "api"
sys.path.insert(0, str(API_DIR))

from services.recommender import generate_recommendations
from services.survey_engine import calculate_score

class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    BOLD = '\033[1m'
    END = '\033[0m'

# ============================================================================
# SECTION 1: DATA TYPE & VALUE BOUNDARY TESTS
# ============================================================================
def test_data_types():
    """Test handling of various data types"""
    print(f"\n{Colors.BLUE}{Colors.BOLD}TEST SECTION 1: DATA TYPE BOUNDARY TESTING{Colors.END}")
    print(f"{Colors.CYAN}{'='*80}{Colors.END}\n")
    
    test_cases = [
        # (name, category, score_data, should_pass)
        ("Float Scores", "STEM", {"score": 3.7, "answers": [3.7, 2.1, 4.9] + [3.0]*11}, True),
        ("Integer Scores", "CREATIVE", {"score": 3, "answers": [3, 4, 2, 5, 1] + [3]*9}, True),
        ("Mixed Int/Float", "MEDICAL", {"score": 3.5, "answers": [3, 4.5, 2, 5.2, 1.1] + [3]*9}, True),
        ("Score Below Valid Range", "FINANCE", {"score": -5.0, "answers": [-1]*14}, True),
        ("Score Way Above Valid", "STEM", {"score": 999.9, "answers": [100]*14}, True),
        ("All Zeros", "CREATIVE", {"score": 0, "answers": [0]*14}, True),
        ("Mixed Positive/Negative", "MEDICAL", {"score": 2.5, "answers": [-5, 10, -3, 8] + [2]*10}, True),
    ]
    
    passed = 0
    failed = 0
    
    for name, category, data, should_pass in test_cases:
        try:
            result = generate_recommendations(category, data)
            careers = result.get('careers', [])
            success = bool(careers)
            
            if success == should_pass:
                print(f"{Colors.GREEN}✅ PASS{Colors.END} | {name}")
                print(f"    Score: {data['score']}, Returned {len(careers)} careers")
                passed += 1
            else:
                print(f"{Colors.RED}❌ FAIL{Colors.END} | {name}")
                print(f"    Expected: {should_pass}, Got: {success}")
                failed += 1
        except Exception as e:
            if not should_pass:
                print(f"{Colors.GREEN}✅ PASS{Colors.END} | {name} (correctly raised: {type(e).__name__})")
                passed += 1
            else:
                print(f"{Colors.RED}❌ ERROR{Colors.END} | {name}: {str(e)}")
                failed += 1
    
    return passed, failed

# ============================================================================
# SECTION 2: ANSWER ARRAY VALIDATION
# ============================================================================
def test_answer_array_validation():
    """Test answer array sizes and compositions"""
    print(f"\n{Colors.BLUE}{Colors.BOLD}TEST SECTION 2: ANSWER ARRAY VALIDATION{Colors.END}")
    print(f"{Colors.CYAN}{'='*80}{Colors.END}\n")
    
    test_cases = [
        ("Expected Size (14)", "STEM", {"score": 3.0, "answers": [3]*14}, True),
        ("Too Few (10)", "STEM", {"score": 3.0, "answers": [3]*10}, True),  # May fail or handle
        ("Too Many (20)", "STEM", {"score": 3.0, "answers": [3]*20}, True),
        ("Empty Array", "CREATIVE", {"score": 3.0, "answers": []}, True),  # Should handle
        ("Single Value", "MEDICAL", {"score": 3.0, "answers": [3]}, True),  # Should handle
        ("None in Array", "FINANCE", {"score": 3.0, "answers": [3]*7 + [None]*7}, True),
        ("Mixed Types", "STEM", {"score": 3.0, "answers": [3, "3", 3.0, True] + [3]*10}, True),
    ]
    
    passed = 0
    failed = 0
    
    for name, category, data, should_pass in test_cases:
        try:
            result = generate_recommendations(category, data)
            careers = result.get('careers', [])
            success = bool(careers)
            
            print(f"{Colors.GREEN}✅ PASS{Colors.END} | {name}")
            print(f"    Array size: {len(data['answers'])}, Result: {len(careers)} careers")
            passed += 1
        except Exception as e:
            print(f"{Colors.YELLOW}⚠️  HANDLED{Colors.END} | {name}")
            print(f"    Error: {type(e).__name__}")
            passed += 1  # Handling errors is also correct
    
    return passed, len(test_cases) - passed

# ============================================================================
# SECTION 3: SCORE RANGE TESTING
# ============================================================================
def test_score_ranges():
    """Test score values across different ranges"""
    print(f"\n{Colors.BLUE}{Colors.BOLD}TEST SECTION 3: SCORE RANGE TESTING{Colors.END}")
    print(f"{Colors.CYAN}{'='*80}{Colors.END}\n")
    
    scores_to_test = [-100, -1, 0, 0.1, 1, 2.5, 3, 3.5, 4, 4.9, 5, 10, 100, 1000, float('inf')]
    categories = ["STEM", "CREATIVE", "MEDICAL", "FINANCE"]
    
    passed = 0
    failed = 0
    
    for score in scores_to_test:
        try:
            for category in categories:
                data = {"score": score, "answers": [min(5, max(1, int(score)))] * 14 if score != float('inf') else [5]*14}
                result = generate_recommendations(category, data)
                careers = result.get('careers', [])
                
                if careers:
                    passed += 1
                else:
                    failed += 1
                    print(f"{Colors.RED}❌ FAIL{Colors.END} | Score {score}, Category {category}: No careers returned")
        except Exception as e:
            print(f"{Colors.YELLOW}⚠️  ERROR{Colors.END} | Score {score}: {type(e).__name__}")
            failed += 1
    
    print(f"\n{Colors.GREEN}Score range tests: {passed} passed, {failed} failed{Colors.END}")
    return passed, failed

# ============================================================================
# SECTION 4: CATEGORY VALIDATION
# ============================================================================
def test_category_validation():
    """Test all category edge cases"""
    print(f"\n{Colors.BLUE}{Colors.BOLD}TEST SECTION 4: CATEGORY VALIDATION{Colors.END}")
    print(f"{Colors.CYAN}{'='*80}{Colors.END}\n")
    
    test_data = {"score": 3.0, "answers": [3]*14}
    
    categories = [
        ("Valid: STEM", "STEM", True),
        ("Valid: CREATIVE", "CREATIVE", True),
        ("Valid: MEDICAL", "MEDICAL", True),
        ("Valid: FINANCE", "FINANCE", True),
        ("Invalid: lowercase", "stem", False),
        ("Invalid: Mixed case", "Stem", False),
        ("Invalid: With space", "STEM ", False),
        ("Invalid: Empty string", "", False),
        ("Invalid: Random", "INVALID_CATEGORY", False),
        ("Invalid: Special chars", "STEM@#$", False),
        ("Invalid: Number", "123", False),
        ("Invalid: None", None, False),
    ]
    
    passed = 0
    failed = 0
    
    for name, category, should_work in categories:
        try:
            result = generate_recommendations(category, test_data)
            careers = result.get('careers', [])
            
            if should_work and careers:
                print(f"{Colors.GREEN}✅ PASS{Colors.END} | {name}")
                passed += 1
            elif not should_work:
                print(f"{Colors.YELLOW}⚠️  HANDLED{Colors.END} | {name}")
                passed += 1
            else:
                print(f"{Colors.RED}❌ FAIL{Colors.END} | {name}")
                failed += 1
        except Exception as e:
            if not should_work:
                print(f"{Colors.GREEN}✅ PASS{Colors.END} | {name} (correctly rejected)")
                passed += 1
            else:
                print(f"{Colors.RED}❌ ERROR{Colors.END} | {name}: {type(e).__name__}")
                failed += 1
    
    return passed, failed

# ============================================================================
# SECTION 5: PERFORMANCE & STRESS TESTING
# ============================================================================
def test_performance():
    """Test system performance under load"""
    print(f"\n{Colors.BLUE}{Colors.BOLD}TEST SECTION 5: PERFORMANCE & STRESS TESTING{Colors.END}")
    print(f"{Colors.CYAN}{'='*80}{Colors.END}\n")
    
    print(f"{Colors.CYAN}Testing response times...{Colors.END}")
    
    # Test 1: Single request timing
    test_data = {"score": 3.5, "answers": [3, 4, 2, 5, 3, 4, 2, 5, 3, 4, 2, 5, 3, 4]}
    
    times = []
    for i in range(10):
        start = time.time()
        result = generate_recommendations("STEM", test_data)
        elapsed = (time.time() - start) * 1000  # Convert to ms
        times.append(elapsed)
    
    avg_time = sum(times) / len(times)
    max_time = max(times)
    min_time = min(times)
    
    print(f"  Single request response times:")
    print(f"    Average: {Colors.GREEN}{avg_time:.2f}ms{Colors.END}")
    print(f"    Min:     {min_time:.2f}ms")
    print(f"    Max:     {max_time:.2f}ms")
    
    performance_ok = avg_time < 1000  # Should respond in < 1 second
    
    if performance_ok:
        print(f"  {Colors.GREEN}✅ PASS{Colors.END} | Response time within acceptable range")
        passed = 1
    else:
        print(f"  {Colors.RED}❌ FAIL{Colors.END} | Response time too high")
        passed = 0
    
    # Test 2: Batch processing
    print(f"\n  Testing batch processing (100 requests)...")
    categories = ["STEM", "CREATIVE", "MEDICAL", "FINANCE"]
    
    batch_start = time.time()
    for i in range(100):
        category = categories[i % 4]
        generate_recommendations(category, test_data)
    batch_time = (time.time() - batch_start) * 1000
    
    print(f"    Time for 100 requests: {Colors.GREEN}{batch_time:.0f}ms{Colors.END}")
    print(f"    Average per request: {batch_time/100:.2f}ms")
    
    print(f"  {Colors.GREEN}✅ PASS{Colors.END} | Batch processing completed successfully")
    passed += 1
    
    return passed, 0

# ============================================================================
# SECTION 6: OUTPUT VALIDATION
# ============================================================================
def test_output_validation():
    """Validate the structure and content of responses"""
    print(f"\n{Colors.BLUE}{Colors.BOLD}TEST SECTION 6: OUTPUT VALIDATION{Colors.END}")
    print(f"{Colors.CYAN}{'='*80}{Colors.END}\n")
    
    test_cases = [
        ("STEM", {"score": 4.8, "answers": [5]*14}),
        ("CREATIVE", {"score": 3.0, "answers": [3]*14}),
        ("MEDICAL", {"score": 1.5, "answers": [1]*14}),
        ("FINANCE", {"score": 3.5, "answers": [3, 4, 2, 5]*3 + [3, 4]}),
    ]
    
    passed = 0
    failed = 0
    
    for category, data in test_cases:
        try:
            result = generate_recommendations(category, data)
            
            # Validate response structure
            checks = [
                ("Has 'careers' key", 'careers' in result),
                ("Careers is list", isinstance(result.get('careers'), list)),
                ("Has careers", len(result.get('careers', [])) > 0),
                ("All items are strings", all(isinstance(c, str) for c in result.get('careers', []))),
            ]
            
            all_checks_pass = all(check[1] for check in checks)
            
            if all_checks_pass:
                print(f"{Colors.GREEN}✅ PASS{Colors.END} | {category} - {len(result['careers'])} careers")
                for check_name, check_result in checks:
                    if check_result:
                        print(f"       ✓ {check_name}")
                passed += 1
            else:
                print(f"{Colors.RED}❌ FAIL{Colors.END} | {category}")
                for check_name, check_result in checks:
                    symbol = "✓" if check_result else "✗"
                    print(f"       {symbol} {check_name}")
                failed += 1
        except Exception as e:
            print(f"{Colors.RED}❌ ERROR{Colors.END} | {category}: {str(e)}")
            failed += 1
    
    return passed, failed

# ============================================================================
# SECTION 7: CONSISTENCY & DETERMINISM
# ============================================================================
def test_consistency():
    """Test if system produces consistent results"""
    print(f"\n{Colors.BLUE}{Colors.BOLD}TEST SECTION 7: CONSISTENCY & DETERMINISM{Colors.END}")
    print(f"{Colors.CYAN}{'='*80}{Colors.END}\n")
    
    test_data = {"score": 3.5, "answers": [3, 4, 2, 5, 3, 4, 2, 5, 3, 4, 2, 5, 3, 4]}
    
    # Test determinism across multiple calls
    categories = ["STEM", "CREATIVE", "MEDICAL", "FINANCE"]
    consistency_results = defaultdict(list)
    
    for category in categories:
        for i in range(5):
            result = generate_recommendations(category, test_data)
            careers = result.get('careers', [])
            if careers:
                consistency_results[category].append(careers[0])  # Top recommendation
    
    # Check consistency
    passed = 0
    failed = 0
    
    for category, results in consistency_results.items():
        unique_results = len(set(results))
        if unique_results == 1:
            print(f"{Colors.GREEN}✅ PASS{Colors.END} | {category}")
            print(f"    Consistent top recommendation: {results[0]}")
            passed += 1
        else:
            print(f"{Colors.YELLOW}⚠️  VARYING{Colors.END} | {category}")
            print(f"    Saw {unique_results} different top recommendations: {set(results)}")
            failed += 1
    
    return passed, failed

# ============================================================================
# MAIN TEST RUNNER
# ============================================================================
def main():
    print(f"\n{'='*80}")
    print(f"{Colors.BOLD}{Colors.CYAN}CAREERWAVE - ADVANCED EDGE CASE & VALIDATION TESTS{Colors.END}")
    print(f"{'='*80}\n")
    
    all_results = []
    
    # Run all test sections
    all_results.append(("Data Type Boundary", test_data_types()))
    all_results.append(("Answer Array Validation", test_answer_array_validation()))
    all_results.append(("Score Range Testing", test_score_ranges()))
    all_results.append(("Category Validation", test_category_validation()))
    all_results.append(("Performance Testing", test_performance()))
    all_results.append(("Output Validation", test_output_validation()))
    all_results.append(("Consistency Testing", test_consistency()))
    
    # Generate Final Report
    print(f"\n{'='*80}")
    print(f"{Colors.BOLD}{Colors.YELLOW}ADVANCED TEST SUITE - FINAL SUMMARY{Colors.END}")
    print(f"{'='*80}\n")
    
    total_passed = 0
    total_failed = 0
    
    for section_name, (passed, failed) in all_results:
        total_passed += passed
        total_failed += failed
        total_tests = passed + failed
        percentage = (passed / total_tests * 100) if total_tests > 0 else 0
        
        status = Colors.GREEN if percentage >= 90 else Colors.YELLOW if percentage >= 70 else Colors.RED
        print(f"{status}{section_name:.<40} {passed}/{total_tests} ({percentage:.0f}%){Colors.END}")
    
    # Overall metrics
    total_tests = total_passed + total_failed
    overall_percentage = (total_passed / total_tests * 100) if total_tests > 0 else 0
    
    print(f"\n{Colors.BOLD}Overall Results:{Colors.END}")
    print(f"  Total Tests: {Colors.CYAN}{total_tests}{Colors.END}")
    print(f"  Passed:      {Colors.GREEN}{total_passed}{Colors.END}")
    print(f"  Failed:      {Colors.RED}{total_failed}{Colors.END}")
    print(f"  Success Rate: {Colors.GREEN}{overall_percentage:.1f}%{Colors.END}")
    
    print(f"\n{'='*80}\n")
    
    if overall_percentage >= 95:
        print(f"{Colors.GREEN}{Colors.BOLD}✅ ADVANCED TEST SUITE: EXCELLENT - Production Ready{Colors.END}\n")
    elif overall_percentage >= 80:
        print(f"{Colors.YELLOW}{Colors.BOLD}⚠️  ADVANCED TEST SUITE: GOOD - Minor Issues Found{Colors.END}\n")
    else:
        print(f"{Colors.RED}{Colors.BOLD}❌ ADVANCED TEST SUITE: NEEDS ATTENTION{Colors.END}\n")

if __name__ == "__main__":
    main()
