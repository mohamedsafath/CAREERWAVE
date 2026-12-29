"""
Career Fit Score Router
=======================
REST API endpoints for the multi-dimensional career fit assessment system.

Endpoints:
- POST /fit-score/report/<career> - Generate comprehensive fit report
- POST /fit-score/dimensions - Calculate individual dimensional scores
- GET /fit-score/adaptive-questions - Get adaptive assessment questions
- POST /fit-score/track-behavior - Track user behavior for dynamic updates
- GET /fit-score/growth-potential/<career> - Get growth and development paths
- GET /fit-score/comparison - Compare fit across multiple careers
"""

import json
import logging
from flask import Blueprint, request, jsonify
from services.career_fit_score import get_fit_scorer
from services.security import get_authenticated_user, require_auth
from services.unified_decision_engine import get_final_recommendation, get_fallback_recommendation

_logger = logging.getLogger(__name__)

fit_score_bp = Blueprint('fit_score', __name__, url_prefix='/fit-score')

# ========================
# 1. COMPREHENSIVE FIT REPORT
# ========================

@fit_score_bp.route('/report/<career>', methods=['POST'])
def generate_fit_report(career):
    """
    Generate comprehensive career fit report.
    
    Request body:
    {
        "student_id": "STU001",
        "marks": 85,
        "subject_preference": "science",
        "learning_speed": "fast",
        "technical_skills": {"programming": 7, "data_analysis": 6},
        "soft_skills": {"communication": 8, "teamwork": 7},
        "interests": ["problem-solving", "technology"],
        "exploration_depth": 75,
        "consistency_score": 80,
        "personality_traits": {
            "team_preference": "team",
            "structure": "structured",
            "risk_tolerance": "moderate",
            "stress_tolerance": 75
        },
        "logical_score": 8,
        "creative_score": 6,
        "analytical_score": 8,
        "behavioral_data": {
            "time_on_career_pages": 120,
            "exploration_spread": 0.3,
            "task_completion_rate": 90
        },
        "context": {
            "family_expectations": 80,
            "geographic_opportunities": 75,
            "financial_feasibility": 70,
            "cultural_alignment": 85
        },
        "data_quality": {
            "completeness_score": 90,
            "consistency_score": 85,
            "time_minutes": 25
        }
    }
    """
    try:
        data = request.get_json()
        if not data:
            return jsonify({
                "error": "No data provided",
                "recommendation": get_fallback_recommendation("Fit-score payload missing; returning safe fallback."),
            }), 400

        # Normalize types so the scorer never crashes on bad input
        for dict_field in ("technical_skills", "soft_skills", "personality_traits",
                           "behavioral_data", "context", "data_quality"):
            if not isinstance(data.get(dict_field), dict):
                data[dict_field] = {}
        if not isinstance(data.get("interests"), list):
            data["interests"] = []
        for num_field in ("exploration_depth", "consistency_score", "logical_score",
                          "creative_score", "analytical_score"):
            try:
                data[num_field] = float(data.get(num_field, 5))
            except (TypeError, ValueError):
                data[num_field] = 5.0

        scorer = get_fit_scorer()
        if scorer is None:
            return jsonify({"error": "Fit scorer not available"}), 500
        
        # Generate report
        report = scorer.generate_career_fit_report(data, career)
        unified = get_final_recommendation({
            "fit_score": report.get("career_fit", {}).get("overall_score", 0),
            "answers": data.get("answers", []),
            "category": data.get("category", "STEM"),
        })
        
        explanation = report.get("explanation") or report.get("career_fit", {}).get("explanation") or ""
        return jsonify({
            "success": True,
            "career": career,
            "report": report,
            "explanation": explanation,
            "recommendation": unified,
        }), 200

    except Exception as e:
        _logger.exception("fit-score/report failed")
        return jsonify({
            "error": "An internal error occurred while generating the report.",
            "recommendation": get_fallback_recommendation("Fit-score report generation failed; fallback used."),
        }), 500


# ========================
# 2. DIMENSIONAL SCORES
# ========================

@fit_score_bp.route('/dimensions', methods=['POST'])
def calculate_dimensions():
    """
    Calculate individual dimension scores without generating full report.
    Useful for progressive assessment.
    """
    try:
        data = request.get_json()
        if not data:
            return jsonify({"error": "No data provided"}), 400
        
        scorer = get_fit_scorer()
        
        # Calculate each dimension separately
        results = {}
        
        # Academic
        if "marks" in data or "subject_preference" in data:
            results["academic"] = scorer.compute_academic_fit(
                data.get("marks", 70),
                data.get("subject_preference", "science"),
                data.get("learning_speed", "average")
            )
        
        # Skill
        if "technical_skills" in data or "soft_skills" in data:
            results["skill"] = scorer.compute_skill_fit(
                data.get("technical_skills", {}),
                data.get("soft_skills", {})
            )
        
        # Interest
        if "interests" in data:
            results["interest"] = scorer.compute_interest_fit(
                data.get("interests", []),
                data.get("exploration_depth", 50),
                data.get("consistency_score", 50)
            )
        
        # Personality
        if "personality_traits" in data:
            results["personality"] = scorer.compute_personality_fit(
                data.get("personality_traits", {})
            )
        
        # Cognitive
        if "logical_score" in data or "creative_score" in data:
            results["cognitive"] = scorer.compute_cognitive_fit(
                data.get("logical_score", 5),
                data.get("creative_score", 5),
                data.get("analytical_score", 5)
            )
        
        # Behavioral
        if "behavioral_data" in data:
            results["behavioral"] = scorer.compute_behavioral_fit(
                data.get("behavioral_data", {})
            )
        
        # Contextual
        if "context" in data:
            results["contextual"] = scorer.compute_contextual_fit(
                data.get("context", {})
            )
        
        return jsonify({
            "success": True,
            "dimensions": results
        }), 200

    except Exception as e:
        _logger.exception("fit-score/dimensions failed")
        return jsonify({"error": "An internal error occurred while calculating dimensions."}), 500


# ========================
# 3. ADAPTIVE QUESTIONS
# ========================

@fit_score_bp.route('/adaptive-questions', methods=['GET'])
def get_adaptive_questions():
    """
    Get adaptive assessment questions.
    
    Query params:
    - difficulty: easy, medium, hard (default: medium)
    - context: JSON string of previous answers (optional)
    """
    try:
        scorer = get_fit_scorer()
        difficulty = request.args.get('difficulty', 'medium')
        
        # Parse context if provided
        context = {}
        context_param = request.args.get('context')
        if context_param:
            try:
                context = json.loads(context_param)
            except (json.JSONDecodeError, ValueError):
                pass
        
        # Generate questions
        questions = scorer.generate_adaptive_questions(context, difficulty)
        
        return jsonify({
            "success": True,
            "difficulty": difficulty,
            "question_count": len(questions),
            "questions": questions
        }), 200
        
    except Exception as e:
        _logger.exception("fit-score/adaptive-questions failed")
        return jsonify({"error": "Unable to generate adaptive questions."}), 500


# ========================
# 4. BEHAVIOR TRACKING
# ========================

@fit_score_bp.route('/track-behavior', methods=['POST'])
@require_auth
def track_behavior():
    """Track user behavior bound to the authenticated session user."""
    try:
        user = get_authenticated_user()
        data = request.get_json(silent=True) or {}
        if not data:
            return jsonify({"error": "No data provided"}), 400

        req_student_id = data.get("student_id")
        if req_student_id is not None and str(req_student_id) != str(user["id"]) and not user.get("is_admin"):
            return jsonify({"error": "Forbidden: cannot modify another student's behavioral record"}), 403

        owner_key = str(user["id"])
        event = data.get("event")
        if not isinstance(event, dict) or not event:
            return jsonify({"error": "event object is required"}), 400

        scorer = get_fit_scorer()
        scorer.track_behavior(owner_key, event)
        insights = scorer.get_behavioral_insights(owner_key)

        return jsonify({
            "success": True,
            "student_id": owner_key,
            "event_tracked": True,
            "behavioral_insights": insights
        }), 200
        
    except Exception as e:
        _logger.exception("fit-score/track-behavior failed")
        return jsonify({"error": "Unable to track behavior."}), 500
# ========================

@fit_score_bp.route('/growth-potential/<career>', methods=['POST'])
def get_growth_potential(career):
    """
    Calculate growth potential and development paths for a career.
    
    Request body:
    {
        "student_id": "STU001",
        "current_fit": 65,
        "skill_gap": 30,
        "knowledge_gap": 40,
        "experience_gap": 50,
        "certification_gap": 20,
        "trainability_score": 75
    }
    """
    try:
        data = request.get_json()
        if not data:
            return jsonify({"error": "No data provided"}), 400
        
        scorer = get_fit_scorer()
        current_fit = data.get("current_fit", 60)
        
        # Calculate growth
        growth = scorer.compute_growth_potential(current_fit, data)
        
        return jsonify({
            "success": True,
            "career": career,
            "growth_potential": growth
        }), 200
        
    except Exception as e:
        _logger.exception("fit-score/growth-potential failed")
        return jsonify({"error": "Unable to compute growth potential."}), 500


# ========================
# 6. MULTI-CAREER COMPARISON
# ========================

@fit_score_bp.route('/comparison', methods=['POST'])
def compare_careers():
    """
    Compare fit scores across multiple careers.
    
    Request body:
    {
        "student_id": "STU001",
        "careers": ["data_scientist", "engineer", "teacher"],
        "student_data": {...}  // same as fit report
    }
    """
    try:
        data = request.get_json()
        if not data:
            return jsonify({"error": "No data provided"}), 400
        
        careers = data.get("careers", [])
        student_data = data.get("student_data", {})
        
        if not careers or not student_data:
            return jsonify({"error": "careers and student_data required"}), 400
        
        scorer = get_fit_scorer()
        
        # Generate reports for each career
        comparisons = []
        for career in careers:
            report = scorer.generate_career_fit_report(student_data, career)
            comparisons.append({
                "career": career,
                "overall_score": report["career_fit"]["overall_score"],
                "fit_label": report["career_fit"]["fit_label"],
                "top_dimension": report["dimensions"][0]["dimension"],
                "top_score": report["dimensions"][0]["score"]
            })
        
        # Sort by score
        comparisons = sorted(comparisons, key=lambda x: x["overall_score"], reverse=True)
        
        return jsonify({
            "success": True,
            "comparison_count": len(comparisons),
            "careers_compared": comparisons,
            "top_fit": comparisons[0] if comparisons else None
        }), 200
        
    except Exception as e:
        _logger.exception("fit-score/comparison failed")
        return jsonify({"error": "Unable to compare careers."}), 500


# ========================
# 7. CONFIDENCE ASSESSMENT
# ========================

@fit_score_bp.route('/confidence-level', methods=['POST'])
def assess_confidence():
    """
    Calculate confidence level of the assessment.
    
    Request body:
    {
        "completeness_score": 85,
        "consistency_score": 80,
        "time_minutes": 20
    }
    """
    try:
        data = request.get_json()
        if not data:
            return jsonify({"error": "No data provided"}), 400
        
        scorer = get_fit_scorer()
        
        # Calculate confidence
        confidence = scorer.calculate_confidence_level(data)
        
        return jsonify({
            "success": True,
            "confidence": confidence
        }), 200
        
    except Exception as e:
        _logger.exception("fit-score/confidence-level failed")
        return jsonify({"error": "Unable to assess confidence."}), 500


# ========================
# 8. BEHAVIORAL INSIGHTS
# ========================

@fit_score_bp.route('/behavioral-insights/<student_id>', methods=['GET'])
@require_auth
def get_behavioral_insights(student_id):
    """Get behavioral insights for the authenticated student (or admin)."""
    try:
        user = get_authenticated_user()
        if str(student_id) != str(user["id"]) and not user.get("is_admin"):
            return jsonify({"error": "Forbidden: cannot access another student's behavioral insights"}), 403

        scorer = get_fit_scorer()
        insights = scorer.get_behavioral_insights(str(student_id))

        if not insights:
            return jsonify({
                "success": True,
                "student_id": str(student_id),
                "message": "No behavioral data collected yet",
                "insights": {}
            }), 200

        return jsonify({
            "success": True,
            "student_id": str(student_id),
            "insights": insights
        }), 200
        
    except Exception as e:
        _logger.exception("fit-score/behavioral-insights failed")
        return jsonify({"error": "Unable to retrieve behavioral insights."}), 500


# ========================
# 9. HEALTH CHECK
# ========================

@fit_score_bp.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint."""
    try:
        scorer = get_fit_scorer()
        model_loaded = scorer.xgb_model is not None
        
        return jsonify({
            "status": "healthy",
            "service": "Career Fit Score System",
            "xgb_model_loaded": model_loaded,
            "endpoints": [
                "POST /fit-score/report/<career>",
                "POST /fit-score/dimensions",
                "GET /fit-score/adaptive-questions",
                "POST /fit-score/track-behavior",
                "POST /fit-score/growth-potential/<career>",
                "POST /fit-score/comparison",
                "POST /fit-score/confidence-level",
                "GET /fit-score/behavioral-insights/<student_id>"
            ]
        }), 200
        
    except Exception as e:
        return jsonify({
            "status": "unhealthy",
            "error": "Service error"
        }), 500
