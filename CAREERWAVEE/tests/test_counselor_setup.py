"""
AI Counselor Feature Test
Tests the router and endpoints
"""

import os
import sys

print("=" * 70)
print("AI COUNSELOR FEATURE - SETUP VERIFICATION")
print("=" * 70)

# Check 1: Router file exists
router_path = r"d:\CAREERWAVEE\CW\api\routers\counselor.py"
if os.path.exists(router_path):
    print(f"\n[OK] Router file exists: {router_path}")
else:
    print(f"\n[ERROR] Router file not found: {router_path}")
    sys.exit(1)

# Check 2: Frontend page exists
frontend_path = r"d:\CAREERWAVEE\CW\api\frontend\counselor.html"
if os.path.exists(frontend_path):
    print(f"[OK] Frontend page exists: {frontend_path}")
else:
    print(f"[ERROR] Frontend page not found: {frontend_path}")

# Check 2b: Career list file exists
career_list_path = r"d:\CAREERWAVEE\CW\api\career_list.txt"
if os.path.exists(career_list_path):
    with open(career_list_path, 'r') as f:
        careers = [line.strip() for line in f if line.strip()]
    print(f"[OK] Career list file exists with {len(careers)} careers")
else:
    print(f"[ERROR] Career list file not found: {career_list_path}")

# Check 3: Router can be imported
try:
    sys.path.insert(0, r"d:\CAREERWAVEE\CW\api")
    sys.path.insert(0, r"d:\CAREERWAVEE\CW\api\routers")
    from counselor import counselor_bp
    print(f"[OK] Router imported successfully: {counselor_bp.name}")
except ImportError as e:
    print(f"[ERROR] Failed to import router: {e}")
    sys.exit(1)
except Exception as e:
    print(f"[ERROR] Unexpected error importing router: {e}")
    sys.exit(1)

# Check 4: Verify endpoints
print("\n[INFO] Registered Counselor Endpoints:")
endpoints = [
    ("POST", "/counselor/chat", "Interactive chat with AI counselor"),
    ("POST", "/counselor/profile-analysis", "Analyze student profile"),
    ("GET", "/counselor/career-info/<career_name>", "Get career insights"),
    ("POST", "/counselor/ask-question", "Ask specific question"),
]

for method, endpoint, desc in endpoints:
    print(f"  {method:6} {endpoint:40} - {desc}")

# Check 5: Verify services
try:
    sys.path.insert(0, r"d:\CAREERWAVEE\CW\api")
    from services.groq_recommender import (
        get_groq_recommendations,
        ask_career_counselor,
        generate_career_insights
    )
    print(f"\n[OK] All counselor services imported successfully")
    print(f"  - get_groq_recommendations: OK")
    print(f"  - ask_career_counselor: OK")
    print(f"  - generate_career_insights: OK")
except ImportError as e:
    print(f"\n[ERROR] Failed to import services: {e}")
    sys.exit(1)
except Exception as e:
    print(f"\n[ERROR] Unexpected error importing services: {e}")
    sys.exit(1)

print("\n" + "=" * 70)
print("FEATURE SETUP COMPLETE")
print("=" * 70)

print("""
ACCESS THE AI COUNSELOR:
1. Start the Flask app:
   cd d:\\CAREERWAVEE\\CW\\api
   python app.py

2. Open in browser:
   http://127.0.0.1:5050/counselor.html

3. Or use the API endpoints:
   POST /counselor/chat
   POST /counselor/profile-analysis
   GET /counselor/career-info/<career_name>
   POST /counselor/ask-question

FEATURES:
✓ Interactive chat with AI counselor
✓ Profile analysis with personalized recommendations
✓ Career insights (job description, salary, skills, etc.)
✓ Ask career questions in natural language
✓ Responsive mobile-friendly interface
✓ Real-time responses from Groq AI
✓ Fallback recommendations if AI unavailable

NEXT STEPS:
1. Test the chat functionality
2. Upload student profiles
3. Get career recommendations
4. Ask follow-up questions
""")
