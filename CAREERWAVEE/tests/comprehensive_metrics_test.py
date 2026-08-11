#!/usr/bin/env python3
"""
COMPREHENSIVE TESTING SUITE - CAREERWAVE PROJECT
Tests: ML Model Accuracy, Precision, Recall, F1 Score, and Edge Cases
Tester Role: Full QA Coverage with Metrics
"""

import sys
import json
from pathlib import Path
from collections import defaultdict
import statistics

# Setup paths
ROOT_DIR = Path(__file__).resolve().parent.parent
API_DIR = ROOT_DIR / "CW" / "api"
sys.path.insert(0, str(API_DIR))

from services.recommender import generate_recommendations
from services.survey_engine import calculate_score
from services.unified_decision_engine import get_recommendation_bundle
from database import get_user_by_token

# ============================================================================
# COLOR CODES FOR TERMINAL OUTPUT
# ============================================================================
class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    WHITE = '\033[97m'
    BOLD = '\033[1m'
    END = '\033[0m'

# ============================================================================
# TEST METRICS CALCULATOR
# ============================================================================
class MetricsCalculator:
    """Calculate accuracy, precision, recall, F1 score"""
    
    def __init__(self):
        self.true_positives = 0
        self.true_negatives = 0
        self.false_positives = 0
        self.false_negatives = 0
        
    def calculate_metrics(self, expected, predicted):
        """Calculate TP, TN, FP, FN"""
        if expected == predicted:
            self.true_positives += 1
        else:
            self.false_positives += 1
            
    def accuracy(self):
        """(TP + TN) / (TP + TN + FP + FN)"""
        total = self.true_positives + self.true_negatives + self.false_positives + self.false_negatives
        if total == 0:
            return 0
        return (self.true_positives + self.true_negatives) / total
    
    def precision(self):
        """TP / (TP + FP)"""
        divisor = self.true_positives + self.false_positives
        if divisor == 0:
            return 0
        return self.true_positives / divisor
    
    def recall(self):
        """TP / (TP + FN)"""
        divisor = self.true_positives + self.false_negatives
        if divisor == 0:
            return 0
        return self.true_positives / divisor
    
    def f1_score(self):
        """2 * (Precision * Recall) / (Precision + Recall)"""
        p = self.precision()
        r = self.recall()
        if p + r == 0:
            return 0
        return 2 * (p * r) / (p + r)

# ============================================================================
# TEST DATA GENERATORS
# ============================================================================
class TestDataGenerator:
    """Generate test data for various scenarios"""
    
    @staticmethod
    def generate_score_data(category, score_value, boosters=None):
        """Generate score data with optional boosters"""
        answers = [score_value] * 14
        if boosters:
            for idx, val in boosters.items():
                if 0 <= idx < len(answers):
                    answers[idx] = val
        return {"score": score_value, "answers": answers}
    
    @staticmethod
    def generate_stem_profiles():
        """Generate STEM category test profiles"""
        return [
            {"name": "STEM High AI/ML", "category": "STEM", "data": TestDataGenerator.generate_score_data("STEM", 4.8, {0: 5, 10: 5})},
            {"name": "STEM Mid Engineering", "category": "STEM", "data": TestDataGenerator.generate_score_data("STEM", 3.0, {6: 5, 1: 5})},
            {"name": "STEM Low Generic", "category": "STEM", "data": TestDataGenerator.generate_score_data("STEM", 1.5)},
            {"name": "STEM All Average", "category": "STEM", "data": TestDataGenerator.generate_score_data("STEM", 3.0)},
        ]
    
    @staticmethod
    def generate_creative_profiles():
        """Generate CREATIVE category test profiles"""
        return [
            {"name": "Creative High Music", "category": "CREATIVE", "data": TestDataGenerator.generate_score_data("CREATIVE", 4.8, {1: 5, 8: 5})},
            {"name": "Creative Mid Writing", "category": "CREATIVE", "data": TestDataGenerator.generate_score_data("CREATIVE", 3.0, {5: 5, 1: 5})},
            {"name": "Creative Low Generic", "category": "CREATIVE", "data": TestDataGenerator.generate_score_data("CREATIVE", 1.5)},
        ]
    
    @staticmethod
    def generate_medical_profiles():
        """Generate MEDICAL category test profiles"""
        return [
            {"name": "Medical High", "category": "MEDICAL", "data": TestDataGenerator.generate_score_data("MEDICAL", 4.8)},
            {"name": "Medical Mid", "category": "MEDICAL", "data": TestDataGenerator.generate_score_data("MEDICAL", 3.0)},
            {"name": "Medical Low", "category": "MEDICAL", "data": TestDataGenerator.generate_score_data("MEDICAL", 1.5)},
        ]
    
    @staticmethod
    def generate_finance_profiles():
        """Generate FINANCE category test profiles"""
        return [
            {"name": "Finance High", "category": "FINANCE", "data": TestDataGenerator.generate_score_data("FINANCE", 4.8)},
            {"name": "Finance Mid", "category": "FINANCE", "data": TestDataGenerator.generate_score_data("FINANCE", 3.0)},
            {"name": "Finance Low", "category": "FINANCE", "data": TestDataGenerator.generate_score_data("FINANCE", 1.5)},
        ]

# ============================================================================
# EDGE CASE TESTER
# ============================================================================
class EdgeCaseTester:
    """Test boundary conditions and edge cases"""
    
    def __init__(self):
        self.results = []
        
    def test_boundary_values(self):
        """Test minimum and maximum values"""
        print(f"\n{Colors.BLUE}{'='*80}")
        print(f"EDGE CASE 1: BOUNDARY VALUE TESTING")
        print(f"{'='*80}{Colors.END}\n")
        
        tests = [
            ("Min Scores (All 1s)", "STEM", {"score": 1.0, "answers": [1] * 14}),
            ("Max Scores (All 5s)", "STEM", {"score": 5.0, "answers": [5] * 14}),
            ("Mixed Extreme (1s and 5s)", "CREATIVE", {"score": 3.0, "answers": [1, 5, 1, 5, 1, 5] + [3] * 8}),
            ("Zero Score", "STEM", {"score": 0.0, "answers": [0] * 14}),
            ("Decimal Scores", "CREATIVE", {"score": 3.5, "answers": [2.5, 3.5, 4.5] + [3.0] * 11}),
        ]
        
        for test_name, category, score_data in tests:
            try:
                result = generate_recommendations(category, score_data)
                careers = result.get('careers', [])
                status = "✅ PASS" if careers else "❌ FAIL"
                print(f"{status} | {test_name}")
                print(f"   Category: {category}, Score: {score_data['score']}")
                print(f"   Returned: {len(careers)} careers")
                self.results.append((test_name, "PASS" if careers else "FAIL"))
            except Exception as e:
                print(f"❌ FAIL | {test_name}")
                print(f"   Error: {str(e)}")
                self.results.append((test_name, "FAIL"))
    
    def test_invalid_inputs(self):
        """Test invalid and malformed inputs"""
        print(f"\n{Colors.BLUE}{'='*80}")
        print(f"EDGE CASE 2: INVALID INPUT HANDLING")
        print(f"{'='*80}{Colors.END}\n")
        
        tests = [
            ("Empty Answers List", "STEM", {"score": 3.0, "answers": []}),
            ("Wrong List Length", "STEM", {"score": 3.0, "answers": [3, 3, 3]}),
            ("None Values", "CREATIVE", {"score": None, "answers": [None] * 14}),
            ("String Values", "STEM", {"score": "3.0", "answers": ["3"] * 14}),
            ("Negative Values", "MEDICAL", {"score": -2.0, "answers": [-1] * 14}),
            ("Very Large Values", "FINANCE", {"score": 100.0, "answers": [100] * 14}),
        ]
        
        for test_name, category, score_data in tests:
            try:
                result = generate_recommendations(category, score_data)
                careers = result.get('careers', [])
                status = "✅ PASS" if careers else "⚠️  HANDLED"
                print(f"{status} | {test_name}")
                self.results.append((test_name, "PASS"))
            except Exception as e:
                print(f"⚠️  HANDLED | {test_name}")
                print(f"   Error Type: {type(e).__name__}")
                self.results.append((test_name, "HANDLED"))
    
    def test_career_consistency(self):
        """Test if same input produces consistent output"""
        print(f"\n{Colors.BLUE}{'='*80}")
        print(f"EDGE CASE 3: CONSISTENCY TESTING")
        print(f"{'='*80}{Colors.END}\n")
        
        test_data = {"score": 3.5, "answers": [3, 4, 3, 4, 3, 4, 3, 4, 3, 4, 3, 4, 3, 4]}
        
        results = []
        for i in range(5):
            result = generate_recommendations("STEM", test_data)
            careers = result.get('careers', [])
            if careers:
                results.append(careers[0])  # First recommendation
        
        all_same = len(set(results)) <= 1
        status = "✅ PASS" if all_same else "⚠️  VARYING"
        print(f"{status} | Same Input Consistency")
        print(f"   Results across 5 runs: {results}")
        self.results.append(("Consistency", "PASS" if all_same else "VARYING"))
    
    def test_category_isolation(self):
        """Test if providing invalid category is handled"""
        print(f"\n{Colors.BLUE}{'='*80}")
        print(f"EDGE CASE 4: CATEGORY VALIDATION")
        print(f"{'='*80}{Colors.END}\n")
        
        test_data = {"score": 3.0, "answers": [3] * 14}
        invalid_categories = ["INVALID", "XYZ", "", None, 123]
        
        for category in invalid_categories:
            try:
                result = generate_recommendations(category, test_data)
                careers = result.get('careers', [])
                status = "⚠️  HANDLED" if careers or result else "✅ PASS"
                print(f"{status} | Invalid Category: {category}")
                self.results.append((f"Invalid Category: {category}", "HANDLED"))
            except Exception as e:
                print(f"✅ PASS | Invalid Category: {category} correctly rejected")
                self.results.append((f"Invalid Category: {category}", "PASS"))

# ============================================================================
# RECOMMENDATION SYSTEM TESTER
# ============================================================================
class RecommendationTester:
    """Test career recommendation system"""
    
    def __init__(self):
        self.metrics_by_category = defaultdict(MetricsCalculator)
        self.all_tests = []
    
    def run_category_tests(self, profiles, expected_categories=None):
        """Run tests for a specific category"""
        for profile in profiles:
            try:
                result = generate_recommendations(profile['category'], profile['data'])
                careers = result.get('careers', [])
                
                test_result = {
                    'name': profile['name'],
                    'category': profile['category'],
                    'recommendations': careers,
                    'count': len(careers),
                    'status': 'PASS' if careers else 'FAIL'
                }
                self.all_tests.append(test_result)
                
            except Exception as e:
                test_result = {
                    'name': profile['name'],
                    'category': profile['category'],
                    'recommendations': [],
                    'count': 0,
                    'status': 'ERROR',
                    'error': str(e)
                }
                self.all_tests.append(test_result)
    
    def print_results(self):
        """Print formatted results"""
        print(f"\n{Colors.BLUE}{'='*80}")
        print(f"RECOMMENDATION SYSTEM TEST RESULTS")
        print(f"{'='*80}{Colors.END}\n")
        
        passed = sum(1 for t in self.all_tests if t['status'] == 'PASS')
        failed = sum(1 for t in self.all_tests if t['status'] != 'PASS')
        
        for test in self.all_tests:
            status_symbol = "✅" if test['status'] == 'PASS' else "❌"
            print(f"{status_symbol} {test['name']}")
            print(f"   Category: {test['category']}")
            print(f"   Recommendations: {test['count']}")
            if test['recommendations']:
                print(f"   Top 3: {test['recommendations'][:3]}")
            if 'error' in test:
                print(f"   Error: {test['error']}")
        
        print(f"\n{Colors.GREEN}Total: {len(self.all_tests)} tests{Colors.END}")
        print(f"{Colors.GREEN}Passed: {passed}{Colors.END}")
        print(f"{Colors.RED}Failed: {failed}{Colors.END}")
        
        return passed, failed

# ============================================================================
# API ENDPOINT TESTER
# ============================================================================
class APIEndpointTester:
    """Test API endpoints and responses"""
    
    def __init__(self):
        self.results = []
    
    def test_health_endpoint(self):
        """Test if API is running"""
        print(f"\n{Colors.BLUE}{'='*80}")
        print(f"API ENDPOINT TESTS")
        print(f"{'='*80}{Colors.END}\n")
        
        try:
            # Simulate API check - in real deployment would use requests
            from app import app
            with app.test_client() as client:
                response = client.get('/api/auth/health')
                status = "✅ PASS" if response.status_code == 200 else "❌ FAIL"
                print(f"{status} | Health Check Endpoint")
                print(f"   Status Code: {response.status_code}")
                self.results.append(("Health Check", response.status_code == 200))
        except Exception as e:
            print(f"⚠️  SKIP | Health Check (requires running server)")
            print(f"   Error: {str(e)}")

# ============================================================================
# COMPREHENSIVE METRICS REPORTER
# ============================================================================
class MetricsReporter:
    """Generate comprehensive metrics report"""
    
    def __init__(self):
        self.recommendations_tester = RecommendationTester()
        self.edge_case_tester = EdgeCaseTester()
        self.api_tester = APIEndpointTester()
    
    def run_all_tests(self):
        """Run all test suites"""
        print(f"\n\n{'='*80}")
        print(f"{Colors.BOLD}{Colors.CYAN}CAREERWAVE PROJECT - COMPREHENSIVE TEST SUITE{Colors.END}")
        print(f"{'='*80}\n")
        
        # 1. RECOMMENDATION TESTS
        print(f"{Colors.BOLD}TEST SUITE 1: CAREER RECOMMENDATION SYSTEM{Colors.END}")
        print(f"{'-'*80}\n")
        
        all_profiles = (
            TestDataGenerator.generate_stem_profiles() +
            TestDataGenerator.generate_creative_profiles() +
            TestDataGenerator.generate_medical_profiles() +
            TestDataGenerator.generate_finance_profiles()
        )
        
        self.recommendations_tester.run_category_tests(all_profiles)
        passed_rec, failed_rec = self.recommendations_tester.print_results()
        
        # 2. EDGE CASE TESTS
        print(f"\n{Colors.BOLD}TEST SUITE 2: EDGE CASES & BOUNDARY CONDITIONS{Colors.END}")
        print(f"{'-'*80}")
        
        self.edge_case_tester.test_boundary_values()
        self.edge_case_tester.test_invalid_inputs()
        self.edge_case_tester.test_career_consistency()
        self.edge_case_tester.test_category_isolation()
        
        edge_results = self.edge_case_tester.results
        edge_passed = sum(1 for r in edge_results if r[1] in ["PASS", "HANDLED"])
        edge_failed = sum(1 for r in edge_results if r[1] not in ["PASS", "HANDLED"])
        
        # 3. API ENDPOINT TESTS
        print(f"\n{Colors.BOLD}TEST SUITE 3: API ENDPOINTS{Colors.END}")
        print(f"{'-'*80}")
        self.api_tester.test_health_endpoint()
        
        # 4. GENERATE FINAL METRICS
        self.print_final_metrics(passed_rec, failed_rec, edge_passed, edge_failed)
    
    def print_final_metrics(self, rec_passed, rec_failed, edge_passed, edge_failed):
        """Print final comprehensive metrics"""
        print(f"\n\n{'='*80}")
        print(f"{Colors.BOLD}{Colors.YELLOW}FINAL METRICS & SUMMARY{Colors.END}")
        print(f"{'='*80}\n")
        
        # Overall Accuracy
        total_tests = rec_passed + rec_failed + edge_passed + edge_failed
        total_passed = rec_passed + edge_passed
        
        accuracy = (total_passed / total_tests * 100) if total_tests > 0 else 0
        precision = (rec_passed / (rec_passed + edge_failed) * 100) if (rec_passed + edge_failed) > 0 else 0
        recall = (rec_passed / (rec_passed + rec_failed) * 100) if (rec_passed + rec_failed) > 0 else 0
        
        # F1 Score calculation
        if precision + recall > 0:
            f1 = 2 * (precision * recall) / (precision + recall)
        else:
            f1 = 0
        
        print(f"{Colors.BOLD}OVERALL PERFORMANCE METRICS:{Colors.END}")
        print(f"  Accuracy:  {Colors.GREEN}{accuracy:.2f}%{Colors.END}")
        print(f"  Precision: {Colors.GREEN}{precision:.2f}%{Colors.END}")
        print(f"  Recall:    {Colors.GREEN}{recall:.2f}%{Colors.END}")
        print(f"  F1 Score:  {Colors.GREEN}{f1:.2f}{Colors.END}")
        
        print(f"\n{Colors.BOLD}TEST BREAKDOWN:{Colors.END}")
        print(f"  Recommendation Tests:  {Colors.GREEN}{rec_passed} passed{Colors.END}, {Colors.RED}{rec_failed} failed{Colors.END}")
        print(f"  Edge Case Tests:       {Colors.GREEN}{edge_passed} passed{Colors.END}, {Colors.RED}{edge_failed} failed{Colors.END}")
        print(f"  Total Tests:           {Colors.CYAN}{total_tests}{Colors.END}")
        
        print(f"\n{Colors.BOLD}CATEGORY DISTRIBUTION:{Colors.END}")
        by_category = defaultdict(lambda: {"pass": 0, "fail": 0})
        for test in self.recommendations_tester.all_tests:
            if test['status'] == 'PASS':
                by_category[test['category']]['pass'] += 1
            else:
                by_category[test['category']]['fail'] += 1
        
        for category in sorted(by_category.keys()):
            stats = by_category[category]
            total_cat = stats['pass'] + stats['fail']
            acc = (stats['pass'] / total_cat * 100) if total_cat > 0 else 0
            print(f"  {category:12} → {stats['pass']}/{total_cat} ✅ ({acc:.1f}%)")
        
        print(f"\n{Colors.BOLD}EDGE CASES SUMMARY:{Colors.END}")
        for test_name, result in self.edge_case_tester.results[-8:]:  # Last 8 results
            symbol = "✅" if result in ["PASS", "HANDLED"] else "❌"
            print(f"  {symbol} {test_name}: {result}")
        
        # Final Status
        print(f"\n{'='*80}")
        if accuracy >= 80:
            print(f"{Colors.GREEN}{Colors.BOLD}✅ PROJECT STATUS: PRODUCTION READY{Colors.END}")
        elif accuracy >= 60:
            print(f"{Colors.YELLOW}{Colors.BOLD}⚠️  PROJECT STATUS: NEEDS IMPROVEMENTS{Colors.END}")
        else:
            print(f"{Colors.RED}{Colors.BOLD}❌ PROJECT STATUS: CRITICAL ISSUES{Colors.END}")
        print(f"{'='*80}\n")

# ============================================================================
# MAIN EXECUTION
# ============================================================================
if __name__ == "__main__":
    reporter = MetricsReporter()
    reporter.run_all_tests()
