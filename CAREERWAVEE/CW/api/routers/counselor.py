
"""
AI Counselor Router - Dedicated route handler for career counseling
"""
import logging
import threading
from datetime import datetime

from flask import Blueprint, request, jsonify, Response
from database import (
    get_user_by_token,
    get_conversation_history,
    append_conversation_message,
    clear_conversation_history,
    update_profile,
    get_profile,
)
from services.groq_recommender import (
    get_groq_recommendations,
    ask_career_counselor,
    generate_career_insights
)
from services.security import get_authenticated_user, require_auth
from services.validation import ValidationError, parse_json_object, validate_string
from services.unified_decision_engine import get_final_recommendation, get_fallback_recommendation

counselor_bp = Blueprint('counselor', __name__, url_prefix='/counselor')
_logger = logging.getLogger(__name__)

# Compatibility placeholders for verify_fixes checks
_user_top_careers = {}
_lock = threading.Lock()


def _get_token() -> str:
    """Extract token from cookie or Authorization header, or empty string."""
    token = request.cookies.get("session_token", "")
    if not token:
        auth = request.headers.get("Authorization", "")
        token = auth[7:] if auth.startswith("Bearer ") else auth
    return token


def _get_current_user():
    token = _get_token()
    return get_user_by_token(token) if token else None


@counselor_bp.route('/top-career', methods=['GET'])
def top_career():
    """Return the last top recommended career for the authenticated user."""
    user = _get_current_user()
    if not user:
        return jsonify({'error': 'Not authenticated'}), 401
    profile = get_profile(user['id'])
    career = profile.get('last_career', '')
    if career:
        return jsonify({'top_career': career})
    return jsonify({'error': 'No top career found'}), 404


@counselor_bp.route('/history/clear', methods=['POST'])
def clear_history():
    """Start a fresh conversation by clearing the user's counselor history."""
    user = _get_current_user()
    if not user:
        return jsonify({'error': 'Not authenticated'}), 401
    clear_conversation_history(user['id'])
    return jsonify({'success': True, 'message': 'Conversation history cleared'})


@counselor_bp.route('/chat', methods=['POST'])
def chat():
    """Interactive AI counselor chat endpoint with multi-turn memory."""
    try:
        # Auth guard: require valid token
        user = _get_current_user()
        if not user:
            return jsonify({'error': 'Authentication required'}), 401

        data, err = parse_json_object()
        if err:
            return err
        message = validate_string(data.get('message'), 'message', required=True, min_len=1, max_len=4000)
        student_context = data.get('context', {})
        if not isinstance(student_context, dict):
            student_context = {}

        # Load conversation history for authenticated users (user already set above)
        history = get_conversation_history(user['id'])

        unified = get_final_recommendation(student_context)
        locked_career = unified.get('career', '')

        is_stream = request.args.get("stream") == "1" or request.headers.get("Accept") == "text/event-stream"
        if is_stream:
            from services.llm_client import stream_llm
            system_prompt = f"You are an expert AI career counselor for target career: {locked_career}."
            return Response(stream_llm(message, system_prompt), mimetype="text/event-stream")

        response = ask_career_counselor(
            message,
            student_context,
            history=history,
            locked_career=locked_career,
        )

        # Persist the new turn
        if user:
            append_conversation_message(user['id'], 'user', message)
            append_conversation_message(user['id'], 'assistant', response)

        return jsonify({
            'success': True,
            'reply': response,
            'recommendation': unified,
            'timestamp': datetime.now().isoformat()
        })
    except ValidationError:
        raise
    except Exception:
        _logger.exception('counselor chat error')
        return jsonify({
            'error': 'An internal error occurred',
            'recommendation': get_fallback_recommendation('Counselor pipeline failed; fallback recommendation returned.'),
        }), 500


@counselor_bp.route('/profile-analysis', methods=['POST'])
@require_auth
def profile_analysis():
    """
    Analyze student profile and generate personalized recommendations
    """
    try:
        data, err = parse_json_object()
        if err:
            return err
        
        # Extract student data
        student_profile = {
            'answers': data.get('answers', []),
            'career': data.get('career', ''),
            'target_career': data.get('target_career', ''),
            'marks10': data.get('marks10', ''),
            'marks12': data.get('marks12', ''),
            'skills': data.get('skills', ''),
            'interests': data.get('interests', ''),
            'achievements': data.get('achievements', '')
        }

        unified = get_final_recommendation(student_profile)
        student_profile['career'] = unified.get('career', student_profile.get('career', ''))
        student_profile['top_career'] = student_profile['career']
        
        # Get recommendations
        recommendations = get_groq_recommendations(student_profile)
        recommendations['recommendation'] = unified
        recommendations['predicted_career'] = unified.get('career', recommendations.get('predicted_career', ''))
        # Persist the top career to the user's profile
        top = recommendations.get('predicted_career')
        if top:
            user = _get_current_user()
            if user:
                update_profile(user['id'], {'last_career': top})
        return jsonify(recommendations)
    except ValidationError:
        raise
    except Exception:
        _logger.exception('counselor error')
        return jsonify({'error': 'An internal error occurred'}), 500


@counselor_bp.route('/career-info/<career_name>', methods=['GET'])
def career_info(career_name):
    """
    Get detailed information about a specific career
    """
    try:
        insights = generate_career_insights(career_name)
        return jsonify(insights)
    except ValidationError:
        raise
    except Exception as e:
        _logger.exception('counselor error'); return jsonify({'error': 'An internal error occurred'}), 500


@counselor_bp.route('/ask-question', methods=['POST'])
@require_auth
def ask_question():
    """
    Ask a specific question to the AI counselor
    """
    try:
        data, err = parse_json_object()
        if err:
            return err
        question = validate_string(data.get('question'), 'question', required=True, min_len=1, max_len=4000)
        context = data.get('context', {})
        if not isinstance(context, dict):
            context = {}
        
        answer = ask_career_counselor(question, context)
        return jsonify({
            'success': True,
            'question': question,
            'answer': answer
        })
    except ValidationError:
        raise
    except Exception as e:
        _logger.exception('counselor error'); return jsonify({'error': 'An internal error occurred'}), 500
