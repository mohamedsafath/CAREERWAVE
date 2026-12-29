from dotenv import load_dotenv
import io
import json
import logging
import math
import os
import threading
import textwrap
from pathlib import Path

# Load environment before importing modules that read configuration at import time.
# Keep existing environment variables authoritative; repository-root .env is supported.
for _env_dir in (Path(__file__).resolve().parent, *Path(__file__).resolve().parents[1:4]):
    _env_file = _env_dir / ".env"
    if _env_file.is_file():
        load_dotenv(dotenv_path=_env_file, override=False)

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import pandas as pd
import requests
from flask import Flask, jsonify, make_response, request, send_from_directory, Response
from flask_cors import CORS
from groq import Groq

from pdf_report import generate_pdf_report, generate_pdf_report_bytes
from routers.auth import auth_bp
from routers.counselor import counselor_bp
from routers.fit_score import fit_score_bp
from services.json_logger import configure_structured_logging
configure_structured_logging()
from services.data_surveys import creative_survey, finance_survey, stem_survey, medical_survey
from services.groq_recommender import generate_career_insights, get_groq_recommendations
from services.recommender import generate_recommendations, recommend_from_profile
from services.survey_engine import calculate_score
from services.career_contracts import (
    infer_category_for_career,
    normalize_career_name,
    try_normalize_category,
)
from services.ml_recommender import experimental_ml_enabled, survey_model_available
from services.unified_decision_engine import (
    get_final_recommendation,
    get_recommendation_bundle,
    get_fallback_recommendation,
)
from database import (
    get_user_by_token,
    save_recommendation_feedback,
    get_feedback_summary,
    save_dashboard_snapshot,
    get_latest_dashboard_snapshot,
)
from services.security import (
    apply_security_headers,
    configure_app_security,
    enforce_csrf_before_request,
    get_authenticated_user,
    require_auth,
)
from services.task_manager import submit_background_task, get_task_status, get_task_result
from services.validation import api_error, parse_json_object, register_error_handlers, validate_string
import uuid as _uuid
from flask import g

# ─── Simple in-memory TTL cache ───────────────────────────────────────────────
import time as _time
import threading as _threading

class _TTLCache:
    def __init__(self, ttl: int = 300):
        self._store: dict = {}
        self._lock = _threading.Lock()
        self._ttl = ttl

    def get(self, key):
        with self._lock:
            entry = self._store.get(key)
            if entry and (_time.monotonic() - entry["ts"]) < self._ttl:
                return entry["val"]
            return None

    def set(self, key, value):
        with self._lock:
            self._store[key] = {"val": value, "ts": _time.monotonic()}

    def delete(self, key):
        with self._lock:
            self._store.pop(key, None)

_mindmap_cache = _TTLCache(ttl=600)   # 10-minute cache for mindmap data/images
_catalog_cache = _TTLCache(ttl=3600)  # 1-hour cache for career list
# ─────────────────────────────────────────────────────────────────────────────

from services.model_registry import get_active_model_path

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"
CAREER_MINDMAPS_PATH = BASE_DIR / "career_mindmaps.json"
CAREER_CATALOG_PATH = BASE_DIR / "career_catalog.json"
CWI_MODEL_PATH = get_active_model_path("xgb_cwi_pipeline", BASE_DIR / "xgb_cwi_pipeline.pkl")
CWI_DATASET_XLSX_PATH = PROJECT_ROOT / "data" / "cwi_dataset_30000.xlsx"
CWI_DATASET_CSV_PATH = PROJECT_ROOT / "data" / "cwi_dataset_30000.csv"
CWI_DASHBOARD_FIXTURE_PATH = BASE_DIR / "fixtures" / "cwi_dashboard_demo.json"
MASTER_DASHBOARD_FIXTURE_PATH = BASE_DIR / "fixtures" / "master_dashboard_demo.json"

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


def _load_json_file(path, default_value):
    try:
        with open(path, "r", encoding="utf-8") as file_obj:
            return json.load(file_obj)
    except FileNotFoundError:
        return default_value
    except Exception as exc:
        logger.warning("Failed to read %s: %s", path, exc)
        return default_value


def _load_career_catalog():
    raw_catalog = _load_json_file(CAREER_CATALOG_PATH, {})
    options = []
    if isinstance(raw_catalog, dict):
        for category, careers in raw_catalog.items():
            if not isinstance(careers, list):
                continue
            for career in careers:
                if isinstance(career, str) and career.strip():
                    options.append({"category": category.strip(), "name": career.strip()})
    return options


CAREER_CATALOG_OPTIONS = _load_career_catalog()
CAREER_TO_CATEGORY = {
    item["name"].strip().lower(): item["category"].strip()
    for item in CAREER_CATALOG_OPTIONS
}


CAREER_CATEGORY_TEMPLATES = {
    "Technology": {
        "education": [
            "Bachelor's in Computer Science/IT or related field",
            "Industry certifications relevant to {career}",
            "Portfolio and project experience",
        ],
        "skills": [
            "Problem solving",
            "Programming and technical tools",
            "System design and collaboration",
        ],
        "career_progression": [
            "Trainee {career}",
            "Junior {career}",
            "{career}",
            "Senior {career}",
            "Lead/Architect in {career}",
        ],
        "alternative_paths": [
            "Technical Consultant",
            "Product and Platform Specialist",
            "Engineering Manager",
        ],
    },
    "Healthcare": {
        "education": [
            "Bachelor's degree in a relevant healthcare discipline",
            "Professional license/certification for {career}",
            "Clinical training/internship",
        ],
        "skills": [
            "Patient care and communication",
            "Clinical decision making",
            "Ethics and attention to detail",
        ],
        "career_progression": [
            "Entry-level {career}",
            "Licensed {career}",
            "Senior {career}",
            "Specialist/Consultant {career}",
            "Department Lead",
        ],
        "alternative_paths": [
            "Healthcare Administration",
            "Medical Education",
            "Clinical Research",
        ],
    },
    "Business & Finance": {
        "education": [
            "Bachelor's in Business/Finance/Commerce",
            "Professional certifications for {career}",
            "Advanced specialization (optional)",
        ],
        "skills": [
            "Analytical thinking",
            "Communication and stakeholder management",
            "Strategy and execution",
        ],
        "career_progression": [
            "Analyst/Associate",
            "{career}",
            "Senior {career}",
            "Manager/Lead",
            "Director/Head",
        ],
        "alternative_paths": [
            "Entrepreneurship",
            "Advisory and consulting",
            "Operations leadership",
        ],
    },
    "Engineering & Trades": {
        "education": [
            "Relevant diploma or bachelor's program",
            "Trade license/certifications for {career}",
            "Apprenticeship/on-site training",
        ],
        "skills": [
            "Technical execution",
            "Safety and quality standards",
            "Troubleshooting and maintenance",
        ],
        "career_progression": [
            "Trainee",
            "Technician/Junior Engineer",
            "{career}",
            "Senior {career}",
            "Supervisor/Project Lead",
        ],
        "alternative_paths": [
            "Site Operations",
            "Quality and Safety Specialist",
            "Independent Contractor",
        ],
    },
    "Creative & Media": {
        "education": [
            "Bachelor's/diploma in a relevant creative field",
            "Portfolio development for {career}",
            "Tools certification (optional)",
        ],
        "skills": [
            "Creativity and storytelling",
            "Design/content production tools",
            "Audience and brand understanding",
        ],
        "career_progression": [
            "Intern/Assistant",
            "Junior {career}",
            "{career}",
            "Senior {career}",
            "Creative Lead/Director",
        ],
        "alternative_paths": [
            "Freelance Specialist",
            "Brand Strategy",
            "Creative Entrepreneurship",
        ],
    },
    "Education & Public Service": {
        "education": [
            "Relevant degree for {career}",
            "Licensing/exam requirements",
            "Field practice/training",
        ],
        "skills": [
            "Communication and leadership",
            "Public service ethics",
            "Problem solving under pressure",
        ],
        "career_progression": [
            "Entry-level role",
            "{career}",
            "Senior {career}",
            "Department/Unit Lead",
            "Policy/Administrative Leadership",
        ],
        "alternative_paths": [
            "Policy and governance",
            "Training and mentoring",
            "Community program management",
        ],
    },
    "Sustainability": {
        "education": [
            "Degree in environmental/sustainability-related domain",
            "Certification in ESG or renewable systems",
            "Applied project experience",
        ],
        "skills": [
            "Sustainability strategy",
            "Data analysis and reporting",
            "Regulatory and impact assessment",
        ],
        "career_progression": [
            "Analyst/Associate",
            "{career}",
            "Senior {career}",
            "Program Lead",
            "Head of Sustainability",
        ],
        "alternative_paths": [
            "Climate risk consulting",
            "Policy advisory",
            "Impact and ESG reporting",
        ],
    },
}


def _render_items(template_items, career_name):
    return [item.format(career=career_name) for item in template_items]


def _build_template_mindmap(career_name, category_name):
    template = CAREER_CATEGORY_TEMPLATES.get(category_name)
    if not template:
        return None
    return {
        "name": career_name,
        "children": [
            {"name": "Education", "children": [{"name": item} for item in _render_items(template["education"], career_name)]},
            {"name": "Skills", "children": [{"name": item} for item in _render_items(template["skills"], career_name)]},
            {
                "name": "Career Progression",
                "children": [{"name": item} for item in _render_items(template["career_progression"], career_name)],
            },
            {
                "name": "Alternative Paths",
                "children": [{"name": item} for item in _render_items(template["alternative_paths"], career_name)],
            },
        ],
    }


def _find_career_mindmap(career_name, mindmaps):
    name_lower = career_name.strip().lower()
    # 1. Exact match
    for mindmap in mindmaps:
        if mindmap.get("name", "").strip().lower() == name_lower:
            return mindmap
    # 2. Exact catalog match → template
    category = CAREER_TO_CATEGORY.get(name_lower)
    if category:
        return _build_template_mindmap(career_name.strip(), category)
    # 3. Fuzzy: mindmap name contains query word or vice-versa
    for mindmap in mindmaps:
        mm_lower = mindmap.get("name", "").strip().lower()
        if name_lower in mm_lower or mm_lower in name_lower:
            return mindmap
    # 4. Fuzzy: catalog key contains query word → template
    for cat_name, cat_category in CAREER_TO_CATEGORY.items():
        if name_lower in cat_name or cat_name in name_lower:
            return _build_template_mindmap(career_name.strip(), cat_category)
    return None


def _mask_secret(secret):
    return "configured" if secret else "missing"

logger.info("GROQ_API_KEY status: %s", _mask_secret(os.getenv("GROQ_API_KEY")))

app = Flask(__name__, static_folder=str(FRONTEND_DIR))
configure_app_security(app)
register_error_handlers(app)
CORS(app, origins=[
    "http://localhost:5050",
    "http://127.0.0.1:5050",
    "http://localhost:3000",
    "http://localhost:8080",
], supports_credentials=True)
app.config['MAX_CONTENT_LENGTH'] = 2 * 1024 * 1024  # 2 MB request size limit


@app.before_request
def _cw_csrf_guard():
    g.request_id = _uuid.uuid4().hex[:12]
    return enforce_csrf_before_request()


@app.after_request
def _cw_security_headers(response):
    response.headers.setdefault("X-Request-ID", getattr(g, "request_id", ""))
    return apply_security_headers(
        response,
        secure_cookies=bool(app.config.get("SESSION_COOKIE_SECURE")),
    )

@app.get("/healthz")
def healthz():
    """Liveness plus feature availability; never expose credentials or paths."""
    return jsonify({
        "status": "ok",
        "features": {
            "cwi_model_loaded": cwi_model is not None,
            "survey_model_loaded": survey_model_available(),
            "cwi_dataset_available": CWI_DATASET_XLSX_PATH.is_file() or CWI_DATASET_CSV_PATH.is_file(),
            "groq_configured": bool(os.getenv("GROQ_API_KEY")),
        },
    })


# Register blueprints
app.register_blueprint(counselor_bp)
app.register_blueprint(fit_score_bp)
app.register_blueprint(auth_bp, url_prefix='/api/auth')

def _render_pdf_bytes_task(pdf_data):
    pdf_bytes = generate_pdf_report_bytes(pdf_data)
    return {"data": pdf_bytes, "content_type": "application/pdf"}

@app.route('/download/pdf', methods=['POST'])
@require_auth
def download_pdf():
    user = get_authenticated_user()
    data, err = parse_json_object(required=False)
    if err:
        return err
    rec = data.get('recommendations') if isinstance(data.get('recommendations'), dict) else {}
    pdf_data = {
        'student_name': data.get('student_name', ''),
        'career': data.get('career', ''),
        'category': data.get('category', ''),
        'score': data.get('score', ''),
        'strength': data.get('strength', ''),
        'cwi': data.get('cwi'),
        'reasons': data.get('reasons', []),
        'disclaimer': data.get('disclaimer', ''),
        'careers': rec.get('careers', []),
        'skills': rec.get('skills', []),
        'exams': rec.get('exams', []),
        'universities': rec.get('universities', []),
        'internships': rec.get('internships', [])
    }

    is_async = data.get("async") or request.headers.get("X-Async-Task") == "1" or request.args.get("async") == "1"
    if is_async:
        task_id = submit_background_task(_render_pdf_bytes_task, pdf_data, owner_id=user["id"])
        return jsonify({
            "status": "pending",
            "task_id": task_id,
            "status_url": f"/download/pdf/status/{task_id}",
            "download_url": f"/download/pdf/result/{task_id}"
        }), 202

    return generate_pdf_report(pdf_data)


@app.route('/download/pdf/status/<task_id>', methods=['GET'])
@require_auth
def download_pdf_status(task_id):
    user = get_authenticated_user()
    st = get_task_status(task_id, owner_id=user["id"])
    if not st:
        return jsonify({"error": "Task not found"}), 404
    if st.get("forbidden"):
        return jsonify({"error": "Forbidden"}), 403
    if st["status"] == "done":
        st["download_url"] = f"/download/pdf/result/{task_id}"
    return jsonify(st), 200


@app.route('/download/pdf/result/<task_id>', methods=['GET'])
@require_auth
def download_pdf_result(task_id):
    user = get_authenticated_user()
    res = get_task_result(task_id, owner_id=user["id"])
    if not res:
        return jsonify({"error": "PDF report not ready or generation failed"}), 404
    if res.get("forbidden"):
        return jsonify({"error": "Forbidden"}), 403
    if res["status"] != "done" or not res.get("result"):
        return jsonify({"error": "PDF report not ready or generation failed"}), 404

    response = make_response(res["result"])
    response.headers.set('Content-Type', 'application/pdf')
    response.headers.set('Content-Disposition', 'attachment; filename=careerwave_report.pdf')
    return response

# Profile-based recommendations endpoint
@app.route('/recommend/profile', methods=['POST'])
def recommend_profile():
    data = request.get_json(silent=True) or {}
    marks10 = data.get('marks10', '')
    marks12 = data.get('marks12', '')
    skills = data.get('skills', '')
    interests = data.get('interests', '')
    achievements = data.get('achievements', '')
    try:
        recommendations = recommend_from_profile(marks10, marks12, skills, interests, achievements)
        return jsonify({'recommendations': recommendations})
    except Exception as e:
        logger.exception('/recommend/profile failed')
        return jsonify({'error': 'An internal error occurred'}), 500


@app.route('/resume/enhance', methods=['POST'])
@require_auth
def resume_enhance():
    """
    Use Groq AI to improve a resume section.
    Body: {"section": "objective|skills|...", "content": "...", "career": "..."}
    Returns: {"enhanced": "...improved text..."}
    """
    data, err = parse_json_object()
    if err:
        return err
    section = validate_string(data.get('section', 'objective'), 'section', required=False, max_len=64) or 'objective'
    content = validate_string(data.get('content'), 'content', required=True, min_len=1, max_len=20000)
    career = validate_string(data.get('career', ''), 'career', required=False, max_len=128)

    try:
        from services.llm_client import call_llm
        career_ctx = f" for a {career} role" if career else ""
        system_prompt = "You are a professional resume writer."
        prompt = (
            f"Improve the following resume '{section}' section{career_ctx}.\n\n"
            f"Original text:\n{content}\n\n"
            "Rewrite it to be:\n"
            "- More professional and impactful\n"
            "- Action-verb led (e.g., 'Developed', 'Led', 'Achieved')\n"
            "- Concise and ATS-friendly\n"
            "- Quantified where possible\n\n"
            "Return ONLY the improved text with no extra commentary."
        )
        enhanced = call_llm(prompt=prompt, system_prompt=system_prompt, max_tokens=500).strip()
        return jsonify({'enhanced': enhanced})
    except Exception:
        logger.exception('/resume/enhance failed')
        return jsonify({'error': 'AI enhancement service unavailable'}), 503

# Dynamic AI-powered recommendations using Groq
@app.route('/recommend/dynamic', methods=['POST'])
@require_auth
def recommend_dynamic():
    """
    Generate dynamic, personalized recommendations using Groq AI
    Combines ML predictions with conversational AI for better insights
    """
    data = request.get_json(silent=True) or {}
    # Accept either a free-form query or a structured profile
    query = data.get('query', None)
    student_profile = {
        'answers': data.get('answers', []),
        'marks10': data.get('marks10', ''),
        'marks12': data.get('marks12', ''),
        'skills': data.get('skills', ''),
        'interests': data.get('interests', ''),
        'achievements': data.get('achievements', '')
    }
    try:
        # If free-form query is provided, use it for Groq prompt
        if query:
            result = get_groq_recommendations({'query': query, **student_profile})
        else:
            result = get_groq_recommendations(student_profile)
        return jsonify(result)
    except Exception as e:
        logger.exception('/recommend/dynamic failed')
        return jsonify({'error': 'An internal error occurred'}), 500

# Career counselor chat endpoint
@app.route('/counselor/ask', methods=['POST'])
@require_auth
def counselor_ask():
    """
    Interactive career counseling - answer student questions
    """
    data, err = parse_json_object()
    if err:
        return err
    question = validate_string(data.get('question'), 'question', required=True, min_len=1, max_len=4000)
    student_context = data.get('student_context', None)
    if student_context is not None and not isinstance(student_context, dict):
        return api_error('VALIDATION_ERROR', "'student_context' must be a JSON object", 400)
    try:
        # Use Groq for real-time, personalized career suggestions
        # Merge question and context into a single profile for Groq
        student_profile = student_context if student_context else {}
        student_profile['query'] = question
        result = get_groq_recommendations(student_profile)
        return jsonify({'answer': result.get('dynamic_recommendations', ''), 'student_profile': result.get('student_profile', {})})
    except Exception as e:
        logger.exception('/counselor/ask failed')
        return jsonify({'error': 'An internal error occurred'}), 500

# Career insights endpoint
@app.route('/career/insights/<career_name>', methods=['GET'])
def career_insights(career_name):
    """
    Get detailed insights about a specific career
    """
    try:
        result = generate_career_insights(career_name)
        return jsonify(result)
    except Exception as e:
        logger.exception('/career/insights failed')
        return jsonify({'error': 'An internal error occurred'}), 500

def _render_mindmap_png_data(career: str) -> dict:
    cache_key = f"img:{career}"
    cached = _mindmap_cache.get(cache_key)
    if cached:
        return cached

    mindmaps = _load_json_file(CAREER_MINDMAPS_PATH, [])
    mindmap = _find_career_mindmap(career, mindmaps)
    if not mindmap:
        raise ValueError(f"Career mindmap for '{career}' not found")

    timeline = []
    qualifications = []
    for child in mindmap.get("children", []):
        if child["name"].lower() == "career progression":
            for i, step in enumerate(child.get("children", []), 1):
                timeline.append({"stage": i, "role": step["name"]})
        if child["name"].lower() == "education":
            qualifications = [e["name"] for e in child.get("children", [])]
    if not timeline:
        timeline = [{"stage": 1, "role": mindmap["name"]}]

    summary = f"Career path for {mindmap['name']}:\n"
    for i, t in enumerate(timeline):
        qualification = qualifications[i] if i < len(qualifications) else "(No specific qualification)"
        summary += f"- Stage {t['stage']}: Role - {t['role']}\n   - Qualification: {qualification}\n"

    labels = []
    max_line_chars = 0
    max_lines = 0
    for item in timeline:
        wrapped_role = textwrap.fill(item["role"], width=14)
        label = f"Stage {item['stage']}\n{wrapped_role}"
        labels.append(label)
        split_lines = label.split("\n")
        max_line_chars = max(max_line_chars, max(len(line) for line in split_lines))
        max_lines = max(max_lines, len(split_lines))

    graph = nx.DiGraph()
    for idx, label in enumerate(labels):
        graph.add_node(label)
        if idx > 0:
            graph.add_edge(labels[idx - 1], label)

    fig_width = max(14, 5.0 * len(labels))
    fig_height = 7.5
    plt.figure(figsize=(fig_width, fig_height), facecolor="#ffffff")
    positions = {node: (idx * 4.5, 0) for idx, node in enumerate(labels)}
    adaptive_node_size = max(9000, (max_line_chars * max_lines) * 500)
    adaptive_font_size = 12 if max_line_chars <= 14 else 10

    nx.draw_networkx_nodes(
        graph,
        positions,
        node_color="#b2e0e6",
        node_size=adaptive_node_size,
        edgecolors="#075460",
        linewidths=3.0,
        node_shape="o",
    )
    nx.draw_networkx_edges(
        graph,
        positions,
        edge_color="#0f7d8b",
        width=3.0,
        arrows=True,
        arrowsize=28,
        arrowstyle="-|>",
        node_size=adaptive_node_size,
    )
    nx.draw_networkx_labels(
        graph,
        positions,
        font_size=adaptive_font_size,
        font_weight="bold",
        font_color="#0f172a",
    )

    plt.title(
        f"Career Path: {mindmap['name']}",
        fontsize=21,
        fontweight="bold",
        color="#075460",
        pad=24,
    )
    plt.axis("off")
    plt.subplots_adjust(left=0.04, right=0.96, top=0.84, bottom=0.2)
    buf = io.BytesIO()
    plt.savefig(buf, format="png", bbox_inches="tight", pad_inches=0.6)
    plt.close()
    buf.seek(0)
    png_bytes = buf.read()

    safe_summary = summary.replace('\n', ' | ').encode('ascii', 'ignore').decode('ascii')
    result = {"png": png_bytes, "summary": safe_summary, "data": png_bytes}
    _mindmap_cache.set(cache_key, result)
    return result


# Career Mindmap PNG API (networkx + matplotlib)
@app.route("/api/career-mindmap-image")
def career_mindmap_image():
    career = request.args.get("career")
    if not career:
        return jsonify({"error": "Missing career parameter"}), 400

    cache_key = f"img:{career}"
    cached = _mindmap_cache.get(cache_key)
    if cached:
        response = make_response(cached["png"])
        response.headers.set('Content-Type', 'image/png')
        response.headers.set('Access-Control-Expose-Headers', 'X-Career-Summary')
        response.headers.set('X-Career-Summary', cached["summary"])
        return response

    is_async = request.args.get("async") == "1" or request.headers.get("X-Async-Task") == "1"
    if is_async:
        task_id = submit_background_task(_render_mindmap_png_data, career)
        return jsonify({
            "status": "pending",
            "task_id": task_id,
            "status_url": f"/api/career-mindmap-image/status/{task_id}",
            "result_url": f"/api/career-mindmap-image/result/{task_id}"
        }), 202

    try:
        data = _render_mindmap_png_data(career)
        response = make_response(data["png"])
        response.headers.set('Content-Type', 'image/png')
        response.headers.set('Access-Control-Expose-Headers', 'X-Career-Summary')
        response.headers.set('X-Career-Summary', data["summary"])
        return response
    except ValueError as ve:
        return jsonify({"error": str(ve)}), 404
    except Exception as e:
        logger.exception("Error rendering mindmap PNG")
        return jsonify({"error": "Failed to render mindmap image"}), 500


@app.route("/api/career-mindmap-image/status/<task_id>")
def career_mindmap_image_status(task_id):
    st = get_task_status(task_id)
    if not st:
        return jsonify({"error": "Task not found"}), 404
    if st["status"] == "done":
        st["image_url"] = f"/api/career-mindmap-image/result/{task_id}"
    return jsonify(st), 200


@app.route("/api/career-mindmap-image/result/<task_id>")
def career_mindmap_image_result(task_id):
    res = get_task_result(task_id)
    if not res or res["status"] != "done" or not res.get("result"):
        return jsonify({"error": "Mindmap image not ready or rendering failed"}), 404

    png_data = res["result"].get("png") if isinstance(res["result"], dict) else res["result"]
    summary = res["result"].get("summary", "") if isinstance(res["result"], dict) else ""
    
    response = make_response(png_data)
    response.headers.set('Content-Type', 'image/png')
    if summary:
        response.headers.set('Access-Control-Expose-Headers', 'X-Career-Summary')
        response.headers.set('X-Career-Summary', summary)
    return response

# Career Mindmap API
@app.route("/api/career-mindmap")
def career_mindmap():
    career = request.args.get("career")
    if not career:
        return jsonify({"error": "Missing career parameter"}), 400
    cache_key = f"json:{career}"
    cached = _mindmap_cache.get(cache_key)
    if cached is not None:
        return jsonify(cached)
    mindmaps = _load_json_file(CAREER_MINDMAPS_PATH, [])
    selected = _find_career_mindmap(career, mindmaps)
    if selected:
        _mindmap_cache.set(cache_key, selected)
        return jsonify(selected)
    return jsonify({"error": "Career not found"}), 404

@app.route("/api/career-mindmap-list")
def career_mindmap_list():
    cached = _catalog_cache.get("career-list")
    if cached is not None:
        return jsonify(cached)
    mindmaps = _load_json_file(CAREER_MINDMAPS_PATH, [])

    grouped = {}
    ordered_categories = []

    for option in CAREER_CATALOG_OPTIONS:
        category = option["category"]
        name = option["name"]
        grouped.setdefault(category, [])
        if category not in ordered_categories:
            ordered_categories.append(category)
        grouped[category].append(name)

    uncategorized = []
    catalog_names = {item["name"].strip().lower() for item in CAREER_CATALOG_OPTIONS}
    for mindmap in mindmaps:
        name = mindmap.get("name", "").strip()
        if name and name.lower() not in catalog_names:
            uncategorized.append(name)

    if uncategorized:
        uncategorized_category = "Additional Careers"
        grouped[uncategorized_category] = sorted(set(uncategorized))
        ordered_categories.append(uncategorized_category)

    career_options = []
    all_names = []
    for category in ordered_categories:
        names = sorted(set(grouped.get(category, [])))
        for name in names:
            career_options.append({"category": category, "name": name})
            all_names.append(name)

    careers = sorted(set(all_names))
    result = {"careers": careers, "career_options": career_options}
    _catalog_cache.set("career-list", result)
    return jsonify(result)

# ----------------------------
# SCOUT CHAT API (GROQ)
# ----------------------------
@app.route("/chat", methods=["POST"])
@require_auth
def chat():
    data, err = parse_json_object()
    if err:
        return err
    message = validate_string(data.get("message"), "message", required=True, min_len=1, max_len=4000)

    try:
        from services.llm_client import call_llm
        reply = call_llm(prompt=message, system_prompt="You are an AI assistant for CareerWave.")
        return jsonify({"reply": reply})
    except Exception:
        logger.exception("/chat failed")
        return api_error("CHAT_ERROR", "An internal error occurred", 500)

@app.route("/")
def home():
    return send_from_directory(app.static_folder, "splash.html")

@app.route("/<path:filename>")
def serve_frontend(filename):
    file_path = os.path.join(app.static_folder, filename)
    if os.path.exists(file_path):
        return send_from_directory(app.static_folder, filename)
    return "Not Found", 404

# ----------------------------
# SURVEY DATA + RECOMMENDATION LOGIC
# ----------------------------
@app.route("/survey/<category>")
def survey(category):
    norm = try_normalize_category(category)
    if norm == "STEM":
        return jsonify({"category": "STEM", "questions": stem_survey})
    elif norm == "CREATIVE":
        return jsonify({"category": "ARTS", "questions": creative_survey})
    elif norm == "FINANCE":
        return jsonify({"category": "FINANCE", "questions": finance_survey})
    elif norm == "MEDICAL":
        return jsonify({"category": "MEDICAL", "questions": medical_survey})
    return jsonify({"error": "Invalid category"}), 400

def _extract_token() -> str:
    token = request.cookies.get("session_token", "")
    if not token:
        auth = request.headers.get("Authorization", "")
        token = auth[7:] if auth.startswith("Bearer ") else auth
    return token


@app.route("/recommend", methods=["POST"])
def recommend():
    try:
        # Soft auth guard: require a valid session token
        _tok = _extract_token()
        if not _tok or not get_user_by_token(_tok):
            return jsonify({"error": "Authentication required"}), 401

        data = request.get_json(silent=True) or {}
        logger.info("/recommend called")

        raw_category = data.get("category")
        answers = data.get("answers")
        user_survey = data.get("userSurvey", {})

        if not raw_category or not str(raw_category).strip():
            return jsonify({
                "error": "Missing category",
                "recommendation": get_fallback_recommendation("Category missing in request.")
            }), 400

        category = try_normalize_category(raw_category)
        if category is None:
            return jsonify({
                "error": "Invalid category",
                "recommendation": get_fallback_recommendation("Invalid category provided.", category=str(raw_category))
            }), 400

        if not isinstance(answers, list) or not (10 <= len(answers) <= 14):
            return jsonify({
                "error": "Invalid answers: must provide between 10 and 14 answers for the survey.",
                "recommendation": get_fallback_recommendation(
                    "Invalid survey answer shape; using safe fallback recommendation.",
                    category=category,
                )
            }), 400

        bundle = get_recommendation_bundle({
            "category": category,
            "answers": answers,
        })
        unified = bundle["recommendation"]
        score_data = bundle["score_data"]
        rec = bundle["rule_recommendations"]
        logger.info("/recommend score + recommendations computed via unified bundle")

        # Merge user survey data into score_data for richer recommendations
        score_data["user_survey"] = user_survey

        # Defensive: ensure score and strength are always present and valid
        score = score_data.get("score")
        # Fallback for missing/invalid/NaN score
        try:
            score = float(score)
            if score != score:  # NaN check
                score = 3.0
        except Exception:
            score = 3.0
        strength = score_data.get("strength")
        if not strength or str(strength).lower() in ("undefined", "none", "nan", ""):
            strength = "General Aptitude"

        # Final catch-all fallback for all fields
        def safe_list(val, default):
            return val if isinstance(val, list) and len(val) > 0 else default

        safe_careers = safe_list(rec.get("careers"), ["Engineer"])
        if unified.get("career") and unified["career"] not in safe_careers:
            safe_careers = [unified["career"]] + safe_careers
        safe_skills = safe_list(rec.get("skills"), ["Mathematics"])
        # career_exams is a dict: {career: [exams]}; pass it through directly
        career_exams = rec.get("career_exams", {})
        if not isinstance(career_exams, dict) or not career_exams:
            career_exams = {}
        # career_colleges is a dict: {career: [colleges]}; pass it through directly
        career_colleges = rec.get("career_colleges", {})
        if not isinstance(career_colleges, dict) or not career_colleges:
            career_colleges = {}
        # career_skills is a dict: {career: [skills]}; pass it through directly
        career_skills = rec.get("career_skills", {})
        if not isinstance(career_skills, dict) or not career_skills:
            career_skills = {}
        # career_internships is a dict: {career: [internships]}; pass it through directly
        career_internships = rec.get("career_internships", {})
        if not isinstance(career_internships, dict) or not career_internships:
            career_internships = {}
        safe_universities = safe_list(
            rec.get("universities"),
            [
                "IIT Bombay",
                "Sathyabama Institute of Science and Technology",
                "VIT Vellore",
                "MIT Manipal"
            ]
        )
        safe_internships = safe_list(rec.get("internships"), ["Siemens Internship"])
        safe_survey = safe_list(rec.get("survey_recommendation"), ["Engineer"])
        safe_grade = safe_list(rec.get("grade_recommendation"), ["Engineer"])

        return jsonify({
            "category": category,
            "score": score,
            "strength": strength,
            "recommendation": unified,
            "experimental_ml": unified.get("experimental_ml", {"enabled": False, "available": False, "status": "disabled"}),
            "recommendations": {
                "careers": safe_careers,
                "skills": safe_skills,
                "career_exams": career_exams,
                "career_colleges": career_colleges,
                "career_skills": career_skills,
                "career_internships": career_internships,
                "universities": safe_universities,
                "internships": safe_internships,
                "survey_recommendation": safe_survey,
                "grade_recommendation": safe_grade
            }
        })
    except Exception as e:
        logger.exception("/recommend failed")
        return jsonify({
            "error": "An internal error occurred",
            "recommendation": get_fallback_recommendation("Unexpected server error while generating recommendation."),
        }), 500

# ----------------------------
# RECOMMENDATION FEEDBACK
# ----------------------------
@app.route("/recommend/feedback", methods=["POST"])
def recommend_feedback():
    """
    Accept thumbs-up (+1) or thumbs-down (-1) for a recommended career.
    Body: {"career": "...", "category": "...", "rating": 1 or -1}
    """
    data = request.get_json(silent=True) or {}
    career = (data.get("career") or "").strip()
    category = (data.get("category") or "").strip()
    rating = data.get("rating")

    if not career or rating not in (1, -1):
        return jsonify({"error": "career and rating (1 or -1) are required"}), 400

    # Resolve user_id if authenticated (optional)
    user_id = None
    token = _extract_token()
    if token:
        user = get_user_by_token(token)
        if user:
            user_id = user["id"]

    feature_snap = data.get("feature_snapshot")
    if isinstance(feature_snap, (dict, list)):
        feature_snap_str = json.dumps(feature_snap)
    elif isinstance(feature_snap, str):
        feature_snap_str = feature_snap
    else:
        answers = data.get("answers")
        feature_snap_str = json.dumps({"answers": answers, "category": category}) if answers else None

    save_recommendation_feedback(user_id, category, career, rating, feature_snap_str)
    label = "👍 Thank you for the feedback!" if rating == 1 else "👎 Thanks, we'll improve!"
    return jsonify({"success": True, "message": label})


@app.route("/api/feedback-summary", methods=["GET"])
def feedback_summary():
    """Admin-only endpoint to view aggregated recommendation ratings."""
    token = _extract_token()
    user = get_user_by_token(token) if token else None
    if not user or not user.get("is_admin"):
        return jsonify({"error": "Admin access required"}), 403
    return jsonify({"feedback": get_feedback_summary()})


# ----------------------------
# SCOUT CHAT API (GROQ / RESILIENT LLM)
# ----------------------------
@app.route("/api/scout", methods=["POST"])
def scout_chat():
    # Auth guard
    _scout_tok = _extract_token()
    if not _scout_tok or not get_user_by_token(_scout_tok):
        return api_error("UNAUTHORIZED", "Authentication required", 401)

    data, err = parse_json_object()
    if err:
        return err
    user_msg = validate_string(data.get("message"), "message", required=True, min_len=1, max_len=4000)

    system_prompt = "You are Scout AI, a career guidance assistant. Always reply in clear, structured bullet points or numbered lists. Be concise and helpful."

    is_stream = request.args.get("stream") == "1" or request.headers.get("Accept") == "text/event-stream"
    from services.llm_client import call_llm, stream_llm

    if is_stream:
        return Response(stream_llm(user_msg, system_prompt), mimetype="text/event-stream")

    try:
        reply = call_llm(prompt=user_msg, system_prompt=system_prompt)
        resp = jsonify({"reply": reply})
        resp.headers['Content-Type'] = 'application/json; charset=utf-8'
        return resp
    except Exception:
        logger.exception("/api/scout failed")
        return api_error("SCOUT_ERROR", "Unable to generate a response right now.", 500)

# ----------------------------
# CWI PREDICTION API
# ----------------------------
try:
    logger.info("Trying to load CWI model from: %s", str(CWI_MODEL_PATH.resolve()))
    cwi_model = joblib.load(CWI_MODEL_PATH)
    logger.info("CWI model loaded successfully")
except Exception as e:
    logger.exception("CWI model not loaded: %s", e)
    cwi_model = None

def _parse_bounded_float(value, name: str, low: float, high: float) -> float:
    if value is None or isinstance(value, bool):
        raise ValueError(f"Missing or invalid '{name}'")
    try:
        num = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"'{name}' must be numeric")
    if not math.isfinite(num):
        raise ValueError(f"'{name}' must be finite")
    if num < low or num > high:
        raise ValueError(f"'{name}' must be between {low:g} and {high:g}")
    return num


def _compute_deterministic_cwi(interest: float, skill: float, academics: float, personality: float, demand: float) -> float:
    """Transparent weighted CWI formula (0-100); not a validated psychometric test."""
    raw = (
        0.30 * interest
        + 0.30 * skill
        + 0.20 * academics
        + 0.12 * personality
        + 0.08 * demand
    )
    return round(max(0.0, min(100.0, raw)), 2)


def _cwi_label(score: float) -> str:
    if score >= 80:
        return "Excellent Fit"
    if score >= 70:
        return "Strong Fit"
    if score >= 60:
        return "Good Fit"
    if score >= 50:
        return "Moderate Fit"
    return "Keep Exploring"


@app.route("/api/predict-cwi", methods=["POST"])
def predict_cwi():
    if cwi_model is None:
        return jsonify({"error": "CWI model unavailable. Install the validated model artifacts."}), 503
    payload = request.get_json(silent=True) or {}
    if not payload:
        return jsonify({"error": "Request payload is required."}), 400
    try:
        df = pd.DataFrame([payload])
        pred = float(cwi_model.predict(df)[0])
        if not math.isfinite(pred):
            return jsonify({"error": "Non-finite prediction produced."}), 500
        return jsonify({"cwi": pred, "scoring_method": "ml_direct"})
    except Exception:
        logger.exception("/api/predict-cwi failed")
        return jsonify({"error": "Prediction failed. Check that payload keys match expected features."}), 400


@app.route("/api/cwi", methods=["POST"])
def cwi_score():
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict) or not payload:
        return jsonify({"error": "Request payload is required."}), 400

    try:
        career_raw = payload.get("career", "")
        career_name = normalize_career_name(career_raw)

        raw_category = payload.get("category")
        if raw_category is not None and str(raw_category).strip():
            canonical_cat = try_normalize_category(raw_category)
            if canonical_cat is None:
                return jsonify({"error": f"Unsupported category: {raw_category}"}), 400
        else:
            canonical_cat = infer_category_for_career(career_name) or try_normalize_category(career_raw)
            if canonical_cat is None:
                if not career_name:
                    return jsonify({"error": "Either 'career' or 'category' is required."}), 400
                canonical_cat = "STEM"

        interest = _parse_bounded_float(payload.get("interest"), "interest", 0.0, 100.0)
        skill = _parse_bounded_float(payload.get("skill"), "skill", 0.0, 100.0)
        academics = _parse_bounded_float(payload.get("academics"), "academics", 0.0, 100.0)
        personality = _parse_bounded_float(payload.get("personality"), "personality", 0.0, 100.0)
        demand = _parse_bounded_float(payload.get("demand"), "demand", 0.0, 100.0)

        survey_answers = payload.get("survey_answers")
        if isinstance(survey_answers, list) and len(survey_answers) >= 5:
            q_vals = [_parse_bounded_float(v, f"survey_answers[{i}]", 1.0, 5.0) for i, v in enumerate(survey_answers[:5])]
        elif any(f"q{i}" in payload for i in range(1, 6)):
            q_vals = [_parse_bounded_float(payload.get(f"q{i}", 3.0), f"q{i}", 1.0, 5.0) for i in range(1, 6)]
        else:
            q_vals = [3.0, 3.0, 3.0, 3.0, 3.0]

        use_ml = experimental_ml_enabled() and canonical_cat in ("STEM", "CREATIVE", "FINANCE")
        if use_ml:
            if cwi_model is None:
                return jsonify({"error": "CWI model unavailable for experimental ML mode."}), 503
            cat_for_model = {"STEM": "STEM", "CREATIVE": "Creative", "FINANCE": "Finance"}[canonical_cat]
            df = pd.DataFrame([{
                "category": cat_for_model,
                "q1": q_vals[0], "q2": q_vals[1], "q3": q_vals[2], "q4": q_vals[3], "q5": q_vals[4],
                "interest_match": interest,
                "skill_match": skill,
                "academic_score": academics,
                "personality_alignment": personality,
                "demand_score": demand,
            }])
            pred = round(max(0.0, min(100.0, float(cwi_model.predict(df)[0]))), 2)
            scoring_method = "ml_experimental"
        else:
            pred = _compute_deterministic_cwi(interest, skill, academics, personality, demand)
            scoring_method = "deterministic"

        return jsonify({
            "career": career_name,
            "category": canonical_cat,
            "cwi": pred,
            "label": _cwi_label(pred),
            "scoring_method": scoring_method,
            "disclaimer": "Indicative alignment score; not a validated psychometric assessment.",
        }), 200
    except ValueError as ve:
        return jsonify({"error": str(ve)}), 400
    except Exception:
        logger.exception("/api/cwi failed")
        return jsonify({"error": "An internal error occurred"}), 500

# ----------------------------
# RUN SERVER
# ----------------------------

career_data_cache = {}

# Load the dataset once in a background thread for performance
def load_career_data():
    global career_data_cache
    try:
        df = pd.read_excel(CWI_DATASET_XLSX_PATH)
    except Exception:
        try:
            df = pd.read_csv(CWI_DATASET_CSV_PATH)
        except Exception as e:
            logger.warning("Could not load CWI dataset: %s", e)
            return
    # Group by career, take mean of features
    for career in df["recommended_career"].unique():
        subset = df[df["recommended_career"] == career]
        if subset.empty:
            continue
        career_data_cache[career] = {
            "interest": float(subset["interest_match"].mean()),
            "skill": float(subset["skill_match"].mean()),
            "academics": float(subset["academic_score"].mean()),
            "personality": float(subset["personality_alignment"].mean()),
            "demand": float(subset["demand_score"].mean())
        }
    logger.info("Loaded career data for %s careers.", len(career_data_cache))

threading.Thread(target=load_career_data, daemon=True).start()

@app.route("/api/career-data")
def get_career_data():
    career = request.args.get("career")
    if not career:
        return jsonify({"error": "Missing career parameter."}), 400
    # Try exact match, then case-insensitive, then closest match
    data = career_data_cache.get(career)
    if not data:
        # Try case-insensitive match
        for k in career_data_cache:
            if k.lower() == career.lower():
                data = career_data_cache[k]
                break
    if not data:
        # Try partial match
        for k in career_data_cache:
            if career.lower() in k.lower():
                data = career_data_cache[k]
                break
    if not data:
        # Return default values if career not found
        data = {
            "interest": 50,
            "skill": 50,
            "academics": 50,
            "personality": 50,
            "demand": 50
        }
    return jsonify(data)

# Dashboard API for CWI Score
_cwi_dashboard_cache: dict | None = None


def _build_cwi_dashboard_cache() -> dict:
    """Load CWI dashboard aggregates from dataset if present, else verified synthetic demo fixture."""
    try:
        try:
            df = pd.read_excel(CWI_DATASET_XLSX_PATH)
        except Exception:
            df = pd.read_csv(CWI_DATASET_CSV_PATH)
        career_counts_series = df["recommended_career"].value_counts()
        career_labels = career_counts_series.index.tolist()
        career_counts_vals = [int(x) for x in career_counts_series.values.tolist()]
        cwi_avgs = [round(float(x), 2) for x in df.groupby("recommended_career")["cwi"].mean().reindex(career_labels).tolist()]
        feature_labels = ["interest_match", "skill_match", "academic_score", "personality_alignment", "demand_score"]
        feature_avgs = [round(float(df[f].mean()), 2) for f in feature_labels]
        return {
            "data_source": "SYNTHETIC_DEMO_AGGREGATE",
            "is_demo_data": True,
            "sample_count": int(len(df)),
            "career_labels": career_labels,
            "career_counts": career_counts_vals,
            "cwi_avgs": cwi_avgs,
            "feature_labels": feature_labels,
            "feature_avgs": feature_avgs,
            "disclaimer": "Synthetic demonstration aggregates only; does not represent real CareerWave users.",
        }
    except Exception:
        if CWI_DASHBOARD_FIXTURE_PATH.is_file():
            return json.loads(CWI_DASHBOARD_FIXTURE_PATH.read_text(encoding="utf-8"))
        raise


# Dashboard TTL Cache instance (5-minute / 300s TTL)
_dashboard_ttl_cache = _TTLCache(ttl=300)


@app.route("/api/cwi-dashboard")
def cwi_dashboard():
    force = request.args.get("force_refresh") == "true"
    cache_key = "dashboard:cwi"

    if not force:
        cached = _dashboard_ttl_cache.get(cache_key)
        if cached:
            resp = make_response(jsonify(cached))
            resp.headers["X-Cache"] = "HIT"
            return resp

    try:
        data = _build_cwi_dashboard_cache()
        _dashboard_ttl_cache.set(cache_key, data)
        save_dashboard_snapshot(cache_key, data)
        resp = make_response(jsonify(data))
        resp.headers["X-Cache"] = "MISS"
        return resp
    except Exception as e:
        logger.exception("/api/cwi-dashboard failed, checking snapshot fallback...")
        snapshot = get_latest_dashboard_snapshot(cache_key)
        if snapshot:
            resp = make_response(jsonify(snapshot))
            resp.headers["X-Cache"] = "FALLBACK"
            return resp
        return jsonify({"error": "CWI dashboard data unavailable."}), 503


# Dashboard API for Master Dataset
@app.route("/api/master-dashboard")
def master_dashboard():
    force = request.args.get("force_refresh") == "true"
    cache_key = "dashboard:master"

    if not force:
        cached = _dashboard_ttl_cache.get(cache_key)
        if cached:
            resp = make_response(jsonify(cached))
            resp.headers["X-Cache"] = "HIT"
            return resp

    try:
        dataset_candidates = [
            str(PROJECT_ROOT / "master_dataset_final_balanced_engineering_medical_arts_finance.csv"),
            str(PROJECT_ROOT / "recommendation_dataset_10000.csv"),
            str(PROJECT_ROOT / "master_dataset_fixed.csv"),
            str(BASE_DIR / "master_dataset_filled.csv")
        ]

        dataset_path = next((path for path in dataset_candidates if os.path.exists(path)), None)
        if not dataset_path:
            if MASTER_DASHBOARD_FIXTURE_PATH.is_file():
                res_data = json.loads(MASTER_DASHBOARD_FIXTURE_PATH.read_text(encoding="utf-8"))
                _dashboard_ttl_cache.set(cache_key, res_data)
                save_dashboard_snapshot(cache_key, res_data)
                resp = make_response(jsonify(res_data))
                resp.headers["X-Cache"] = "DEMO"
                return resp
            snapshot = get_latest_dashboard_snapshot(cache_key)
            if snapshot:
                resp = make_response(jsonify(snapshot))
                resp.headers["X-Cache"] = "FALLBACK"
                return resp
            return jsonify({"error": "No dashboard dataset found"}), 404

        df = pd.read_csv(dataset_path)

        career_candidates = ["recommended_career", "career_label", "cmeta_career_name", "career", "Careers"]
        career_col = next((col for col in career_candidates if col in df.columns), None)
        if not career_col:
            return jsonify({
                "error": f"No supported career column found in dataset. Expected one of: {career_candidates}"
            }), 500

        df = df[df[career_col].notna()]

        career_counts = df[career_col].value_counts().head(15)
        career_labels = career_counts.index.tolist()
        career_data = career_counts.values.tolist()

        bar_labels = career_labels
        bar_data = career_data

        metric_candidates = ["score", "overall_grade", "cwi"]
        metric_col = next((col for col in metric_candidates if col in df.columns), None)
        if metric_col:
            line_data = (
                df.groupby(career_col)[metric_col]
                .mean()
                .reindex(career_labels)
                .fillna(0)
                .tolist()
            )
        else:
            line_data = [len(df[df[career_col] == label]) for label in career_labels]
        
        res_data = {
            "career_labels": career_labels,
            "pie_data": career_data,
            "bar_labels": bar_labels,
            "bar_data": bar_data,
            "line_labels": career_labels,
            "line_data": line_data,
            "total_records": len(df),
            "total_careers": len(df[career_col].unique()),
            "dataset_used": os.path.basename(dataset_path),
            "career_column": career_col,
            "success": True
        }

        _dashboard_ttl_cache.set(cache_key, res_data)
        save_dashboard_snapshot(cache_key, res_data)
        resp = make_response(jsonify(res_data))
        resp.headers["X-Cache"] = "MISS"
        return resp
    except FileNotFoundError:
        logger.exception("/api/master-dashboard dataset not found, checking snapshot fallback...")
        snapshot = get_latest_dashboard_snapshot(cache_key)
        if snapshot:
            resp = make_response(jsonify(snapshot))
            resp.headers["X-Cache"] = "FALLBACK"
            return resp
        return jsonify({"error": "Dashboard dataset not found"}), 404
    except Exception as e:
        logger.exception("/api/master-dashboard failed, checking snapshot fallback...")
        snapshot = get_latest_dashboard_snapshot(cache_key)
        if snapshot:
            resp = make_response(jsonify(snapshot))
            resp.headers["X-Cache"] = "FALLBACK"
            return resp
        return jsonify({"error": "An internal error occurred"}), 500

logger.info("Flask app starting. Registered routes: %s",
            [str(r) for r in app.url_map.iter_rules()])

if __name__ == "__main__":
    port = int(os.getenv("PORT", 5050))
    app.run(host="0.0.0.0", debug=False, port=port, threaded=True)