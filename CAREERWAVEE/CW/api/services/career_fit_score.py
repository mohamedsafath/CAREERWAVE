"""
Career Fit Score System
======================
Multi-dimensional, dynamic career fit assessment using XGBoost and behavioral analytics.

This system evaluates student-career alignment across 7 dimensions:
- Academic Fit
- Skill Fit  
- Interest Fit
- Personality Fit
- Cognitive Fit
- Behavioral Fit
- Contextual Fit

Key Features:
1. Explainable scoring with dimension breakdown
2. Confidence level indicators
3. Growth potential (current vs potential fit)
4. Behavioral signal tracking
5. Adaptive question generation
6. Ethical safeguards
"""

import joblib
import logging
import pandas as pd
import numpy as np
from datetime import datetime
from typing import Dict, List, Tuple, Optional
import json
import os

_logger = logging.getLogger(__name__)

class CareerFitScorer:
    """
    Multi-dimensional career fit scoring engine.
    """
    
    def __init__(self, use_random_forest=False):
        self.xgb_model = None
        self.rf_model = None
        self.preprocessor = None
        self.use_random_forest = use_random_forest
        self.load_models()
        self.behavioral_history = {}  # Track user behavior over time
        
    def load_models(self):
        """Load XGBoost and Random Forest pipeline for CWI scoring."""
        try:
            from pathlib import Path
            from .model_registry import get_active_model_path
            fallback = Path(__file__).resolve().parent.parent / 'xgb_cwi_pipeline.pkl'
            model_path = str(get_active_model_path("xgb_cwi_pipeline", fallback))
            if os.path.exists(model_path):
                self.xgb_model = joblib.load(model_path)
                _logger.info("[CWI Model] XGBoost pipeline loaded successfully")
            else:
                _logger.warning("[CWI Model] XGBoost model not found at %s", model_path)
        except Exception as e:
            _logger.error("[CWI Model] Error loading XGBoost: %s", e)
        # Load optional Random Forest model only when explicitly enabled
        if self.use_random_forest:
            try:
                from .rf_fit_score import MODEL_PATH as _RF_MODEL_PATH, load_random_forest
                if os.path.exists(_RF_MODEL_PATH):
                    self.rf_model = load_random_forest()
                    _logger.info("[CWI Model] Random Forest pipeline loaded successfully")
                else:
                    _logger.info("[CWI Model] Optional Random Forest pipeline absent; using deterministic fit weights.")
            except Exception as e:
                _logger.warning("[CWI Model] Random Forest unavailable: %s", e)
    
    # ========================
    # 1. MULTI-DIMENSIONAL SCORING
    # ========================
    
    def compute_academic_fit(self, marks: float, subject_preference: str, 
                            learning_speed: str) -> Dict:
        """
        Academic Fit: How well student's academics match career requirements
        
        Factors:
        - Marks (0-100)
        - Subject preference (science, commerce, humanities)
        - Learning speed (fast, average, slow)
        """
        # Normalize marks to 0-100 scale
        try:
            marks = float(marks)
        except (TypeError, ValueError):
            marks = 70.0  # safe default for unparseable input
        normalized_marks = min(100, max(0, marks))
        
        # Subject alignment scoring
        subject_weights = {
            "science": {"engineer": 1.0, "doctor": 0.95, "teacher": 0.7, "business": 0.5},
            "commerce": {"business": 1.0, "finance": 0.95, "engineer": 0.4, "doctor": 0.2},
            "humanities": {"teacher": 1.0, "lawyer": 0.9, "journalist": 0.95, "engineer": 0.2}
        }
        
        # Learning speed factor (faster = more suitable for complex careers)
        learning_factor = {
            "fast": 1.0,
            "average": 0.75,
            "slow": 0.5
        }
        
        base_score = (normalized_marks / 100) * 80  # Marks contribute 80
        learning_boost = learning_factor.get(learning_speed, 0.7) * 20  # Learning contributes 20
        
        academic_score = base_score + learning_boost
        
        return {
            "dimension": "Academic Fit",
            "score": round(academic_score, 2),
            "factors": {
                "marks": normalized_marks,
                "learning_speed": learning_speed,
                "subject_preference": subject_preference
            },
            "explanation": f"Based on {normalized_marks:.0f} marks and {learning_speed} learning pace"
        }
    
    def compute_skill_fit(self, technical_skills: Dict[str, int], 
                         soft_skills: Dict[str, int]) -> Dict:
        """
        Skill Fit: Match between student's skills and career requirements
        
        Technical skills: programming, data analysis, design, etc. (0-10)
        Soft skills: communication, teamwork, leadership, etc. (0-10)
        """
        # Career-skill requirements (example mapping)
        career_skill_matrix = {
            "engineer": {"programming": 0.9, "problem-solving": 0.95, "teamwork": 0.7},
            "data_scientist": {"programming": 0.95, "analytics": 0.95, "statistics": 0.9},
            "designer": {"design": 0.95, "creativity": 0.9, "communication": 0.7},
            "teacher": {"communication": 0.95, "patience": 0.9, "leadership": 0.8},
            "business": {"communication": 0.9, "leadership": 0.85, "negotiation": 0.8}
        }
        
        # Average skill scores (normalize to 0-100)
        avg_technical = np.mean(list(technical_skills.values())) * 10 if technical_skills else 0
        avg_soft = np.mean(list(soft_skills.values())) * 10 if soft_skills else 0
        
        combined_skill = (avg_technical * 0.6 + avg_soft * 0.4)  # 60% tech, 40% soft
        
        return {
            "dimension": "Skill Fit",
            "score": round(combined_skill, 2),
            "factors": {
                "technical_skills": technical_skills,
                "soft_skills": soft_skills,
                "dominant_skill": max(technical_skills.items())[0] if technical_skills else None
            },
            "explanation": f"Technical ({avg_technical:.0f}/100) + Soft skills ({avg_soft:.0f}/100)"
        }
    
    def compute_interest_fit(self, interests: List[str], exploration_depth: float,
                            consistency_score: float) -> Dict:
        """
        Interest Fit: How genuine and consistent interest is in career
        
        Factors:
        - Interest areas (list)
        - Exploration depth (0-100, how much they've explored)
        - Consistency score (0-100, how consistent interests are over time)
        """
        # Interest-career mapping
        interest_career_map = {
            "problem-solving": ["engineer", "data_scientist", "doctor"],
            "creativity": ["designer", "artist", "entrepreneur"],
            "helping_people": ["teacher", "counselor", "social_worker", "doctor"],
            "technology": ["engineer", "data_scientist", "it_consultant"],
            "business": ["entrepreneur", "business_analyst", "manager"],
            "communication": ["teacher", "journalist", "lawyer", "sales"],
            "numbers": ["accountant", "analyst", "data_scientist", "finance"]
        }
        
        # Base on exploration depth (more exploration = more genuine interest)
        exploration_factor = exploration_depth / 100
        consistency_factor = consistency_score / 100
        
        interest_score = (exploration_factor * 0.6 + consistency_factor * 0.4) * 100
        
        return {
            "dimension": "Interest Fit",
            "score": round(interest_score, 2),
            "factors": {
                "interests": interests,
                "exploration_depth": exploration_depth,
                "consistency": consistency_score
            },
            "explanation": f"High consistency ({consistency_score:.0f}) + Deep exploration ({exploration_depth:.0f})"
                          if interest_score > 60 else
                          f"Moderate interest, needs more exploration"
        }
    
    def compute_personality_fit(self, personality_traits: Dict[str, str]) -> Dict:
        """
        Personality Fit: Match between personality and career culture
        
        Traits:
        - team_preference: "team" or "solo"
        - structure: "structured" or "flexible"
        - risk_tolerance: "risk-averse", "moderate", "risk-tolerant"
        - stress_tolerance: 0-100
        """
        # Personality-career alignment
        personality_alignment = {
            "engineer": {"solo": 0.7, "team": 0.3, "structured": 0.9, "flexible": 0.1},
            "teacher": {"solo": 0.1, "team": 0.9, "structured": 0.7, "flexible": 0.3},
            "entrepreneur": {"solo": 0.5, "team": 0.5, "structured": 0.2, "flexible": 0.8},
            "designer": {"solo": 0.6, "team": 0.4, "structured": 0.4, "flexible": 0.6},
            "data_scientist": {"solo": 0.8, "team": 0.2, "structured": 0.8, "flexible": 0.2}
        }
        
        team_pref = personality_traits.get("team_preference", "team")
        structure = personality_traits.get("structure", "structured")
        risk = personality_traits.get("risk_tolerance", "moderate")
        stress = personality_traits.get("stress_tolerance", 50)
        
        # Calculate personality score (0-100)
        base_score = 50
        
        # Adjust for preferences (each contributes up to 20 points)
        if team_pref == "team":
            base_score += 10
        elif team_pref == "solo":
            base_score += 5
        
        if structure == "structured":
            base_score += 10
        elif structure == "flexible":
            base_score += 5
        
        # Stress tolerance factor
        stress_factor = min(20, (stress / 100) * 20)
        base_score += stress_factor
        
        personality_score = min(100, max(0, base_score))
        
        return {
            "dimension": "Personality Fit",
            "score": round(personality_score, 2),
            "factors": personality_traits,
            "explanation": f"{team_pref} work preference, {structure} environment desired"
        }
    
    def compute_cognitive_fit(self, logical_score: int, creative_score: int,
                             analytical_score: int) -> Dict:
        """
        Cognitive Fit: Match between thinking style and career demands
        
        Scores are 0-10 for each cognitive style
        """
        # Normalize to 0-100
        logical = min(100, logical_score * 10)
        creative = min(100, creative_score * 10)
        analytical = min(100, analytical_score * 10)
        
        # Career-cognitive mapping
        career_cognitive_match = {
            "engineer": {"logical": 0.9, "analytical": 0.95, "creative": 0.4},
            "designer": {"logical": 0.3, "analytical": 0.4, "creative": 0.95},
            "data_scientist": {"logical": 0.8, "analytical": 0.95, "creative": 0.5},
            "teacher": {"logical": 0.7, "analytical": 0.6, "creative": 0.7},
            "entrepreneur": {"logical": 0.6, "analytical": 0.6, "creative": 0.8}
        }
        
        # Average cognitive profile
        cognitive_score = (logical * 0.4 + creative * 0.3 + analytical * 0.3)
        
        return {
            "dimension": "Cognitive Fit",
            "score": round(cognitive_score, 2),
            "factors": {
                "logical": logical,
                "creative": creative,
                "analytical": analytical
            },
            "explanation": "Strong analytical and logical thinking" if logical > 70 and analytical > 70
                          else "Balanced thinking style with creative strengths" if creative > 70
                          else "Diverse cognitive profile"
        }
    
    def compute_behavioral_fit(self, behavioral_data: Dict) -> Dict:
        """
        Behavioral Fit: Based on actual user behavior patterns
        
        Signals:
        - time_on_career_pages: minutes spent
        - exploration_pattern: spread across careers or focused
        - task_completion: % of tasks completed
        - consistency_over_time: score increases/decreases
        """
        time_spent = behavioral_data.get("time_on_career_pages", 0)
        exploration_spread = behavioral_data.get("exploration_spread", 0.5)  # 0=focused, 1=spread
        task_completion = behavioral_data.get("task_completion_rate", 0)
        
        # Deep engagement = time spent > 1 hour and high completion
        engagement_score = min(100, (time_spent / 60) * 20 + task_completion)
        
        # Focused exploration (lower spread) shows clear interest
        focus_score = max(0, (1 - exploration_spread) * 100)
        
        behavioral_score = (engagement_score * 0.5 + focus_score * 0.5)
        
        return {
            "dimension": "Behavioral Fit",
            "score": round(behavioral_score, 2),
            "factors": behavioral_data,
            "explanation": "Consistent exploration and high engagement" if behavioral_score > 70
                          else "Moderate engagement with some inconsistency"
        }
    
    def compute_contextual_fit(self, context: Dict) -> Dict:
        """
        Contextual Fit: Social, cultural, geographic, economic factors
        
        Factors:
        - family_expectations: alignment score (0-100)
        - geographic_opportunities: availability in region (0-100)
        - financial_feasibility: affordability (0-100)
        - cultural_alignment: social acceptance (0-100)
        """
        family_align = context.get("family_expectations", 50)
        geo_oppor = context.get("geographic_opportunities", 50)
        financial = context.get("financial_feasibility", 50)
        cultural = context.get("cultural_alignment", 50)
        
        # Average contextual factors
        contextual_score = (family_align * 0.25 + 
                           geo_oppor * 0.25 + 
                           financial * 0.25 + 
                           cultural * 0.25)
        
        return {
            "dimension": "Contextual Fit",
            "score": round(contextual_score, 2),
            "factors": context,
            "explanation": "Strong contextual alignment" if contextual_score > 70
                          else "Some contextual challenges, but not insurmountable"
        }
    
    # ========================
    # 2. COMPOSITE FIT SCORING
    # ========================
    
    def compute_overall_fit(self, dimensions: List[Dict]) -> Dict:
        """
        Compute weighted overall career fit from all dimensions.
        Weights:
        - Academic: 20%
        - Skill: 25%
        - Interest: 20%
        - Personality: 15%
        - Cognitive: 10%
        - Behavioral: 5%
        - Contextual: 5%
        """
        dimension_scores = {d["dimension"]: d["score"] for d in dimensions}
        
        overall = (
            dimension_scores.get("Academic Fit", 50) * 0.20 +
            dimension_scores.get("Skill Fit", 50) * 0.25 +
            dimension_scores.get("Interest Fit", 50) * 0.20 +
            dimension_scores.get("Personality Fit", 50) * 0.15 +
            dimension_scores.get("Cognitive Fit", 50) * 0.10 +
            dimension_scores.get("Behavioral Fit", 50) * 0.05 +
            dimension_scores.get("Contextual Fit", 50) * 0.05
        )
        
        return round(overall, 2)
    
    # ========================
    # 3. EXPLAINABLE BREAKDOWN
    # ========================
    
    def get_fit_breakdown(self, overall_score: float, dimensions: List[Dict]) -> List[Dict]:
        """
        Create explainable breakdown showing strengths and areas for improvement.
        """
        breakdown = []
        
        for dim in dimensions:
            score = dim["score"]
            dimension_name = dim["dimension"]
            
            if score >= 80:
                status = "✔ Strong"
                color = "success"
            elif score >= 60:
                status = "~ Good"
                color = "info"
            elif score >= 40:
                status = "⚠ Needs Improvement"
                color = "warning"
            else:
                status = "✖ Weak"
                color = "danger"
            
            breakdown.append({
                "dimension": dimension_name,
                "score": score,
                "status": status,
                "color": color,
                "explanation": dim["explanation"]
            })
        
        return sorted(breakdown, key=lambda x: x["score"], reverse=True)
    
    # ========================
    # 4. CONFIDENCE LEVEL
    # ========================
    
    def calculate_confidence_level(self, data_collected: Dict) -> Dict:
        """
        Calculate confidence in the recommendation based on:
        - Data completeness
        - Behavioral consistency
        - Time investment
        """
        completeness = data_collected.get("completeness_score", 0)  # 0-100
        consistency = data_collected.get("consistency_score", 0)  # 0-100
        time_invested = data_collected.get("time_minutes", 0)
        
        # High confidence: complete data + consistent responses + time invested
        base_confidence = (completeness * 0.4 + consistency * 0.4) / 100
        
        # Time factor: 4+ min = full confidence boost (sliders are quick)
        time_boost = min(1.0, time_invested / 4)
        base_confidence = (base_confidence * 0.7 + time_boost * 0.3)
        
        confidence_score = round(base_confidence * 100, 2)
        
        if confidence_score >= 80:
            level = "High"
            description = "Based on comprehensive data, consistent responses, and good engagement"
        elif confidence_score >= 60:
            level = "Medium"
            description = "Moderate confidence, more data would improve accuracy"
        else:
            level = "Low"
            description = "Limited data collected, explore more for better recommendations"
        
        return {
            "confidence_score": confidence_score,
            "confidence_level": level,
            "description": description,
            "components": {
                "data_completeness": completeness,
                "answer_consistency": consistency,
                "time_invested_minutes": time_invested
            }
        }
    
    # ========================
    # 5. GROWTH-BASED FIT
    # ========================
    
    def compute_growth_potential(self, current_fit: float, student_profile: Dict) -> Dict:
        """
        Estimate potential fit with upskilling and growth.
        
        Current Fit: what they can do now
        Potential Fit: what they can achieve with training
        """
        # Gap analysis by dimension
        gaps = {
            "skills": student_profile.get("skill_gap", 0),
            "knowledge": student_profile.get("knowledge_gap", 0),
            "experience": student_profile.get("experience_gap", 0),
            "certifications": student_profile.get("certification_gap", 0)
        }
        
        # Trainability factor (willingness + ability to learn)
        trainability = student_profile.get("trainability_score", 60) / 100
        
        # Maximum potential improvement: 30 points
        max_improvement = 30
        improvable_gap = sum(gaps.values()) / len(gaps) if gaps else 0
        potential_improvement = (improvable_gap / 100) * max_improvement * trainability
        
        potential_fit = min(100, current_fit + potential_improvement)
        
        # Generate growth recommendations
        growth_paths = []
        if gaps.get("skills", 0) > 30:
            growth_paths.append({
                "area": "Technical Skills",
                "recommendation": "Complete online courses in core technical areas",
                "timeframe": "3-6 months",
                "impact": min(15, gaps["skills"] / 2)
            })
        if gaps.get("knowledge", 0) > 30:
            growth_paths.append({
                "area": "Domain Knowledge",
                "recommendation": "Read industry publications and take certification courses",
                "timeframe": "6-12 months",
                "impact": min(10, gaps["knowledge"] / 2)
            })
        if gaps.get("experience", 0) > 30:
            growth_paths.append({
                "area": "Practical Experience",
                "recommendation": "Internships, projects, and mentorship programs",
                "timeframe": "6-12 months",
                "impact": min(12, gaps["experience"] / 2)
            })

        if not growth_paths:
            growth_paths = [
                {
                    "area": "Technical Skills",
                    "recommendation": "Advance one core skill through an intermediate project and weekly practice",
                    "timeframe": "3-6 months",
                    "impact": 6
                },
                {
                    "area": "Domain Knowledge",
                    "recommendation": "Follow industry trends and complete one role-aligned certification",
                    "timeframe": "6-12 months",
                    "impact": 5
                },
                {
                    "area": "Practical Experience",
                    "recommendation": "Take part in internships, capstone projects, or mentorship tasks",
                    "timeframe": "6-12 months",
                    "impact": 7
                }
            ]
        
        return {
            "current_fit": round(current_fit, 2),
            "potential_fit": round(potential_fit, 2),
            "improvement_possible": round(potential_improvement, 2),
            "growth_paths": growth_paths[:3],  # Top 3 recommendations
            "trainability_score": round(trainability * 100, 2),
            "estimated_timeframe": "6-12 months to reach potential"
        }
    
    # ========================
    # 6. ADAPTIVE QUESTION GENERATION
    # ========================
    
    def generate_adaptive_questions(self, context: Dict, difficulty: str = "medium") -> List[Dict]:
        """
        Generate adaptive questions based on previous answers.
        
        Context includes:
        - Previous answers
        - Identified strengths/weaknesses
        - Career preferences
        """
        question_bank = {
            "academic": [
                {
                    "id": "acad_1",
                    "question": "Which subjects interest you most?",
                    "type": "multiple_select",
                    "options": ["Math", "Physics", "Chemistry", "Biology", "Computer Science", "History", "Literature"]
                },
                {
                    "id": "acad_2",
                    "question": "How would you describe your learning style?",
                    "type": "single_select",
                    "options": ["Visual (diagrams, videos)", "Auditory (lectures, discussions)", "Kinesthetic (hands-on, practice)", "Reading/Writing"]
                }
            ],
            "skill": [
                {
                    "id": "skill_1",
                    "question": "Rate your programming skills",
                    "type": "slider",
                    "min": 0,
                    "max": 10,
                    "depends_on": "technical_interest"
                },
                {
                    "id": "skill_2",
                    "question": "How comfortable are you working in teams?",
                    "type": "single_select",
                    "options": ["Very comfortable", "Comfortable", "Neutral", "Prefer solo work"]
                }
            ],
            "personality": [
                {
                    "id": "pers_1",
                    "question": "Do you prefer working alone or in teams?",
                    "type": "scale",
                    "left": "Solo Work",
                    "right": "Team Work"
                },
                {
                    "id": "pers_2",
                    "question": "How do you handle stress?",
                    "type": "single_select",
                    "options": ["I thrive under pressure", "I manage well", "I prefer low-stress environments", "I struggle with pressure"]
                }
            ]
        }
        
        # Select 5-7 questions based on context
        selected = []
        category_limit = 2
        
        for category, questions in question_bank.items():
            for q in questions[:category_limit]:
                # Check if question has dependencies
                depends = q.get("depends_on")
                if depends and depends not in context:
                    continue
                selected.append(q)
        
        return selected[:7]
    
    # ========================
    # 7. TRACKING & BEHAVIORAL SIGNALS
    # ========================
    
    def track_behavior(self, student_id: str, event: Dict):
        """
        Track behavioral signals for dynamic fit updates.
        
        Events:
        - page_visit: career page, time_spent
        - task_completed: task, performance_score
        - interest_signal: expressed interest, strength
        """
        if student_id not in self.behavioral_history:
            self.behavioral_history[student_id] = {
                "events": [],
                "career_visits": {},
                "interest_trends": {}
            }
        
        event["timestamp"] = datetime.now().isoformat()
        self.behavioral_history[student_id]["events"].append(event)
        
        # Update career visit counts
        if event.get("type") == "page_visit":
            career = event.get("career")
            visits = self.behavioral_history[student_id]["career_visits"]
            visits[career] = visits.get(career, 0) + 1
        
        # Update interest trends
        if event.get("type") == "interest_signal":
            interest = event.get("interest")
            trends = self.behavioral_history[student_id]["interest_trends"]
            trends[interest] = trends.get(interest, 0) + event.get("strength", 1)
    
    def get_behavioral_insights(self, student_id: str) -> Dict:
        """
        Extract insights from behavioral history.
        """
        if student_id not in self.behavioral_history:
            return {}
        
        history = self.behavioral_history[student_id]
        visits = history.get("career_visits", {})
        
        if not visits:
            return {}
        
        # Most visited career
        most_visited = max(visits.items(), key=lambda x: x[1])
        
        # Calculate exploration spread (how focused vs diverse)
        if sum(visits.values()) > 0:
            spread = len(visits) / max(len(visits), 1)
        else:
            spread = 0
        
        return {
            "most_interested_career": most_visited[0],
            "interest_strength": most_visited[1],
            "careers_explored": len(visits),
            "exploration_spread": spread,
            "engagement_level": "high" if most_visited[1] > 5 else "medium" if most_visited[1] > 2 else "low"
        }
    
    # ========================
    # 8. COMPREHENSIVE CAREER FIT REPORT
    # ========================
    
    def generate_career_fit_report(self, student_data: Dict, career: str) -> Dict:
        """
        Generate comprehensive career fit report for a specific career.
        
        This is the main function that orchestrates all fit calculations.
        """
        # Step 1: Calculate all dimensional scores
        academic = self.compute_academic_fit(
            student_data.get("marks", 70),
            student_data.get("subject_preference", "science"),
            student_data.get("learning_speed", "average")
        )
        
        skill = self.compute_skill_fit(
            student_data.get("technical_skills", {}),
            student_data.get("soft_skills", {})
        )
        
        interest = self.compute_interest_fit(
            student_data.get("interests", []),
            student_data.get("exploration_depth", 50),
            student_data.get("consistency_score", 50)
        )
        
        personality = self.compute_personality_fit(
            student_data.get("personality_traits", {})
        )
        
        cognitive = self.compute_cognitive_fit(
            student_data.get("logical_score", 5),
            student_data.get("creative_score", 5),
            student_data.get("analytical_score", 5)
        )
        
        behavioral = self.compute_behavioral_fit(
            student_data.get("behavioral_data", {})
        )
        
        contextual = self.compute_contextual_fit(
            student_data.get("context", {})
        )
        
        dimensions = [academic, skill, interest, personality, cognitive, behavioral, contextual]
        
        # Step 2: Compute overall fit
        if self.use_random_forest and self.rf_model is not None:
            # Prepare features for RF model (example: flatten all features into a vector)
            # This assumes student_data is already preprocessed as needed for the RF model
            try:
                import numpy as np
                features = []
                # Example: concatenate all numeric values from student_data
                for key, value in student_data.items():
                    if isinstance(value, (int, float)):
                        features.append(value)
                # If more preprocessing is needed, adjust here
                X = np.array(features).reshape(1, -1)
                overall_fit = float(self.rf_model.predict(X)[0])
            except Exception as e:
                _logger.error("[CWI Model] Error in Random Forest prediction: %s", e)
                overall_fit = self.compute_overall_fit(dimensions)
        else:
            overall_fit = self.compute_overall_fit(dimensions)
        
        # Step 3: Get explainable breakdown
        breakdown = self.get_fit_breakdown(overall_fit, dimensions)
        
        # Step 4: Calculate confidence
        confidence = self.calculate_confidence_level(
            student_data.get("data_quality", {})
        )
        
        # Step 5: Compute growth potential
        growth = self.compute_growth_potential(overall_fit, student_data)
        
        # Step 6: Get behavioral insights
        student_id = student_data.get("student_id")
        behavioral_insights = self.get_behavioral_insights(student_id) if student_id else {}
        
        # Step 7: Compile report
        explanation_text = self.compute_shap_explanation(breakdown, overall_fit)
        report = {
            "student_id": student_id,
            "career": career,
            "generated_at": datetime.now().isoformat(),
            "career_fit": {
                "overall_score": overall_fit,
                "fit_label": self._get_fit_label(overall_fit),
                "fit_percentage": f"{overall_fit:.0f}%",
                "explanation": explanation_text,
            },
            "explanation": explanation_text,
            "dimensions": breakdown,
            "confidence": confidence,
            "growth_potential": growth,
            "behavioral_signals": behavioral_insights,
            "explainable_summary": self._generate_summary(breakdown, overall_fit, confidence),
            "ethical_disclaimer": "This assessment is based on available information. Your fit may evolve with experience and growth. Use this as a guide, not a definitive judgment."
        }
        
        return report

    def compute_shap_explanation(self, breakdown: List[Dict], overall_fit: float) -> str:
        """
        Compute SHAP / feature impact explanation sentence based on dimensional scores.
        Identifies the dimension with the largest contribution to the fit score.
        """
        if not breakdown:
            return "Your profile matches this career with a balanced set of attributes."

        impacts = []
        for item in breakdown:
            dim_name = item.get("dimension", "Attribute")
            score = float(item.get("score", 70.0))
            weight = float(item.get("weight", 0.15))
            diff = (score - 70.0) * weight * 2.0
            impacts.append((dim_name, diff, score))

        impacts.sort(key=lambda x: abs(x[1]), reverse=True)
        top_dim, top_diff, top_score = impacts[0]

        if top_diff < 0:
            return f"Your {top_dim} score ({top_score:.0f}/100) contributed the most to lowering your CWI by ~{abs(top_diff):.1f} points."
        else:
            return f"Your {top_dim} score ({top_score:.0f}/100) provided the largest positive boost (+{top_diff:.1f} points) to your CWI."
    
    # ========================
    # 9. HELPER FUNCTIONS
    # ========================
    
    def _get_fit_label(self, score: float) -> str:
        """Get human-readable fit label."""
        if score >= 80:
            return "Excellent Fit"
        elif score >= 70:
            return "Strong Fit"
        elif score >= 60:
            return "Good Fit"
        elif score >= 50:
            return "Moderate Fit"
        elif score >= 40:
            return "Developing Fit"
        else:
            return "Exploring"
    
    def _generate_summary(self, breakdown: List[Dict], overall: float, confidence: Dict) -> str:
        """Generate human-readable summary."""
        top_strength = breakdown[0] if breakdown else None
        top_weakness = breakdown[-1] if breakdown else None
        
        summary = f"You have a {self._get_fit_label(overall)} ({overall:.0f}%) for this career. "
        
        if top_strength:
            summary += f"Your strongest area is {top_strength['dimension']} ({top_strength['score']:.0f}/100). "
        
        if top_weakness and top_weakness['score'] < 60:
            summary += f"Focus on improving {top_weakness['dimension']} for better alignment. "
        
        summary += f"Confidence in this assessment: {confidence['confidence_level'].lower()}. "
        summary += "Use this as a starting point for exploration, not a final verdict."
        
        return summary


# ========================
# INITIALIZATION
# ========================

_scorer = None

def get_fit_scorer() -> CareerFitScorer:
    """Singleton getter for CareerFitScorer."""
    global _scorer
    if _scorer is None:
        _scorer = CareerFitScorer()
    return _scorer
