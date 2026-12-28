"""
Dynamic career recommendations using Groq AI
Generates personalized, conversational recommendations based on student profile
"""

import logging
import os
from .ml_recommender import predict_role
from services.llm_client import call_llm, stream_llm

_logger = logging.getLogger(__name__)

def get_groq_recommendations(student_profile):
    """
    Generate dynamic, personalized career recommendations using resilient LLM client
    """
    try:
        career = student_profile.get("career") or student_profile.get("target_career") or "Career"
        background = student_profile.get("background", "")
        marks10 = student_profile.get("marks10", "Not provided")
        marks12 = student_profile.get("marks12", "Not provided")
        skills = student_profile.get("skills", "Not specified")
        interests = student_profile.get("interests", "Not specified")
        achievements = student_profile.get("achievements", "Not mentioned")
        
        system_prompt = "You are an expert AI career counselor."
        prompt = f"""A student wants feedback on the career: {career}.

Student background: {background}
10th Grade Marks: {marks10}
12th Grade Marks: {marks12}
Skills: {skills}
Interests: {interests}
Achievements: {achievements}

Please provide:
1. Honest feedback on their suitability for {career}
2. Skills and qualifications needed for {career}
3. Step-by-step plan to achieve {career} (courses, exams, internships)
4. Any gaps or areas to improve
5. Encouragement and actionable advice

Focus ONLY on the given career and the student's information. Do not suggest other careers."""
        
        ai_response = call_llm(prompt=prompt, system_prompt=system_prompt, max_tokens=2000)
        return {
            "success": True,
            "predicted_career": career,
            "dynamic_recommendations": ai_response,
            "student_profile": {
                "marks10": marks10,
                "marks12": marks12,
                "skills": skills,
                "interests": interests,
                "achievements": achievements
            }
        }
    
    except Exception as e:
        _logger.warning("Groq API call failed, falling back to ML: %s", e)
        # Fallback: Generate recommendations based on ML prediction only
        try:
            answers = student_profile.get("answers", [])
            predicted_career = predict_role(answers[:5], category=student_profile.get("category"), score=student_profile.get("score")) if isinstance(answers, list) else "Unknown"
            if predicted_career == "Unknown":
                return {
                    "success": False,
                    "predicted_career": student_profile.get("career") or student_profile.get("target_career"),
                    "dynamic_recommendations": "AI guidance is temporarily unavailable. Explore your chosen career and consult a counselor.",
                    "note": "No ML prediction available",
                }
            
            fallback_recommendation = f"""
CAREER RECOMMENDATION (Based on ML Analysis)
=============================================

Predicted Career Path: {predicted_career}

Based on your quiz scores and interests, {predicted_career} appears to be a strong match for you.

RECOMMENDED NEXT STEPS:
1. Research the {predicted_career} role in detail
2. Connect with professionals in this field
3. Pursue relevant internships or projects
4. Consider courses that align with this path
5. Track your progress and revisit recommendations

Note: For more detailed personalized guidance, please check back soon or speak with your counselor.
            """
            
            return {
                "success": True,
                "predicted_career": predicted_career,
                "dynamic_recommendations": fallback_recommendation,
                "note": "Generated using ML analysis (Groq AI temporarily unavailable)",
                "student_profile": {
                    "marks10": student_profile.get("marks10", ""),
                    "marks12": student_profile.get("marks12", ""),
                    "interests": student_profile.get("interests", ""),
                    "achievements": student_profile.get("achievements", "")
                }
            }
        except Exception as fallback_e:
            return {
                "error": f"Failed to generate recommendations: {str(e)}",
                "recommendations": []
            }


def ask_career_counselor(question, student_context=None, history=None, locked_career=None):
    """
    Interactive career counseling chat - answer student questions based on context.
    history: list of {"role": "user"|"assistant", "content": "..."} for multi-turn memory.
    """
    try:
        career = None
        if student_context:
            career = student_context.get('career') or student_context.get('top_career')
        if locked_career:
            career = locked_career

        context = ""
        if student_context:
            context = (
                "Student Context:\n"
                f"- Target Career: {career or 'Not specified'}\n"
                f"- Skills: {student_context.get('skills', 'Not specified')}\n"
                f"- Interests: {student_context.get('interests', 'Not specified')}\n"
                f"- Marks 10th: {student_context.get('marks10', 'Not specified')}\n"
                f"- Marks 12th: {student_context.get('marks12', 'Not specified')}\n"
            )

        system_prompt = (
            "You are an expert AI career counselor.\n"
            "Your response must be specific to the student's target career.\n"
            "Never give generic advice that fits any career.\n"
            f"{context}\n"
            "Keep responses clear, concise, and structured with markdown headers."
        )

        full_prompt = ""
        if history:
            for turn in history[-6:]:
                role = turn.get("role", "user")
                content = turn.get("content", "")
                full_prompt += f"{role.capitalize()}: {content}\n"
        full_prompt += f"User: {question}"

        return call_llm(prompt=full_prompt, system_prompt=system_prompt, max_tokens=1000)
    except Exception as e:
        # Fallback: Generate helpful response based on common career questions
        response = ""
        question_lower = question.lower()
        target_career = None
        if student_context:
            target_career = student_context.get('career') or student_context.get('top_career')

        if target_career:
            career_lower = target_career.lower()

            if "it professional" in career_lower or "software" in career_lower or "full stack" in career_lower or "developer" in career_lower:
                return (
                    f"Career Focus\n{target_career}\n\n"
                    "6-Month Career-Specific Roadmap (Month 1 to Month 6)\n"
                    "Month 1: Master JavaScript, Git/GitHub, HTTP basics, and clean coding habits for IT roles.\n"
                    "Month 2: Build frontend skills with React and responsive UI patterns.\n"
                    "Month 3: Learn backend with Node.js + Express and build REST APIs.\n"
                    "Month 4: Work with SQL (PostgreSQL/MySQL), authentication (JWT), and role-based access.\n"
                    "Month 5: Build and deploy 2 full-stack projects (e.g., job portal, task manager) on Render/Vercel.\n"
                    "Month 6: Prepare IT interviews (DSA + API design), resume, and apply for software internships/jobs.\n\n"
                    "Skills To Master For This Career\n"
                    "JavaScript/TypeScript, React, Node.js, SQL, API design, debugging, Git workflows, communication.\n\n"
                    "Projects/Portfolio For This Career\n"
                    "1) Full-stack Career Guidance app with auth + dashboard.\n"
                    "2) REST API + database project with pagination/search/filtering.\n"
                    "3) Role-based admin/user app deployed with CI-ready repo structure.\n\n"
                    "Internships/Job Prep For This Career\n"
                    "Target Software Engineer Intern / Junior IT roles, practice LeetCode (easy-medium), and prepare GitHub project walkthroughs.\n\n"
                    "Mistakes To Avoid In This Career\n"
                    "Avoid tutorial-only learning, no-deployment portfolios, and resumes without measurable project impact."
                )

            if "data analyst" in career_lower or "business analyst" in career_lower:
                return (
                    f"Career Focus\n{target_career}\n\n"
                    "6-Month Career-Specific Roadmap (Month 1 to Month 6)\n"
                    "Month 1: Master Excel (pivot tables, lookup functions) and SQL basics for analytics.\n"
                    "Month 2: Learn data cleaning + EDA using Python (pandas, matplotlib/seaborn).\n"
                    "Month 3: Build dashboard skills in Power BI or Tableau.\n"
                    "Month 4: Create 2 business case studies with KPIs and decision recommendations.\n"
                    "Month 5: Learn A/B testing, cohort analysis, and stakeholder storytelling.\n"
                    "Month 6: Apply for analyst internships/jobs with a metrics-driven portfolio.\n\n"
                    "Skills To Master For This Career\n"
                    "SQL, Excel, Power BI/Tableau, statistics, business communication, problem framing.\n\n"
                    "Projects/Portfolio For This Career\n"
                    "1) Sales performance dashboard.\n"
                    "2) Customer churn analysis with recommendations.\n"
                    "3) Marketing funnel conversion analysis.\n\n"
                    "Internships/Job Prep For This Career\n"
                    "Prepare SQL rounds, dashboard walkthroughs, and business insight presentation practice.\n\n"
                    "Mistakes To Avoid In This Career\n"
                    "Avoid reporting numbers without insights and avoid dashboards without business context."
                )

            if "data scientist" in career_lower or "ai engineer" in career_lower:
                return (
                    f"Career Focus\n{target_career}\n\n"
                    "6-Month Career-Specific Roadmap (Month 1 to Month 6)\n"
                    "Month 1: Build Python, statistics, and linear algebra fundamentals.\n"
                    "Month 2: Learn ML basics with scikit-learn and model evaluation metrics.\n"
                    "Month 3: Build supervised learning project with proper feature engineering.\n"
                    "Month 4: Learn NLP or time-series and deploy one model as API.\n"
                    "Month 5: Build end-to-end ML pipeline project and document experiments.\n"
                    "Month 6: Participate in Kaggle + apply for ML/AI internships with portfolio.\n\n"
                    "Skills To Master For This Career\n"
                    "Python, pandas, scikit-learn, model evaluation, feature engineering, SQL, communication.\n\n"
                    "Projects/Portfolio For This Career\n"
                    "1) Prediction model with explainability.\n"
                    "2) NLP classifier with deployment endpoint.\n"
                    "3) Dashboard showing model performance drift/metrics.\n\n"
                    "Internships/Job Prep For This Career\n"
                    "Prepare ML fundamentals, project trade-off explanations, and practical notebook-to-production discussions.\n\n"
                    "Mistakes To Avoid In This Career\n"
                    "Avoid copying notebooks without understanding features, leakage, and evaluation strategy."
                )

            if "journalist" in career_lower or "content" in career_lower or "media" in career_lower:
                return (
                    f"Career Focus\n{target_career}\n\n"
                    "6-Month Career-Specific Roadmap (Month 1 to Month 6)\n"
                    "Month 1: Build news writing fundamentals, headline writing, and fact-checking workflow.\n"
                    "Month 2: Publish weekly articles (local news, opinion, explainers) on Medium/Substack.\n"
                    "Month 3: Learn interview techniques and produce 5 interview-based stories.\n"
                    "Month 4: Build multimedia skills (Canva/video editing/basic podcast production).\n"
                    "Month 5: Create niche beat portfolio (tech, politics, sports, finance, etc.).\n"
                    "Month 6: Pitch stories to digital publications and apply for newsroom internships.\n\n"
                    "Skills To Master For This Career\n"
                    "Research, source verification, concise writing, interviewing, ethics, multimedia storytelling.\n\n"
                    "Projects/Portfolio For This Career\n"
                    "1) 10 published articles in a focused beat.\n"
                    "2) 3 long-form investigative/explainer pieces.\n"
                    "3) 1 multimedia story package (article + video/audio).\n\n"
                    "Internships/Job Prep For This Career\n"
                    "Build a clips portfolio, prepare editorial pitch emails, and practice newsroom-style deadlines.\n\n"
                    "Mistakes To Avoid In This Career\n"
                    "Avoid weak sourcing, unverified claims, and inconsistent publishing cadence."
                )

            return (
                f"Career Focus\n{target_career}\n\n"
                "6-Month Career-Specific Roadmap (Month 1 to Month 6)\n"
                f"Month 1: Identify core skills and tools used in {target_career}.\n"
                f"Month 2: Complete one beginner course specifically for {target_career}.\n"
                f"Month 3: Build first portfolio project directly relevant to {target_career}.\n"
                f"Month 4: Build second project that matches real tasks in {target_career}.\n"
                f"Month 5: Prepare resume + portfolio tailored to {target_career} roles.\n"
                f"Month 6: Apply to internships/jobs specifically for {target_career}.\n\n"
                "Skills To Master For This Career\n"
                f"Master technical and communication skills that are explicitly required in {target_career}.\n\n"
                "Projects/Portfolio For This Career\n"
                f"Create 2-3 portfolio artifacts that mirror real work done in {target_career}.\n\n"
                "Internships/Job Prep For This Career\n"
                f"Practice interview questions and practical tasks specific to {target_career}.\n\n"
                "Mistakes To Avoid In This Career\n"
                f"Avoid generic preparation and keep your roadmap fully aligned to {target_career}."
            )
        fallback_responses = {
            "salary": "Salaries vary by career, experience, and location. Entry-level positions typically start at 3-5 LPA, while experienced professionals can earn 15-50+ LPA depending on the field.",
            "skill": "The most in-demand skills right now include programming, data analysis, digital marketing, and soft skills like communication and problem-solving.",
            "course": "Consider pursuing relevant courses on platforms like Coursera, Udemy, or from institutes like NASSCOM. Hands-on projects are crucial for skill development.",
            "internship": "Internships are great for gaining real-world experience. Look for internships on platforms like LinkedIn, AngelList, or your college placement cell.",
            "career": "Your choice of career should align with your skills, interests, and values. Consider shadowing professionals or informational interviews.",
            "education": "Further education like Master's degrees, certifications, or specialized diplomas can enhance your career prospects.",
            "startup": "Starting your own venture requires market research, a solid business plan, and understanding your target audience.",
            "abroad": "Working abroad requires visa sponsorship, relevant qualifications, and sometimes language skills. Consider countries with good opportunities in your field.",
            "dsa": "**DSA Practice Path for Beginners on LeetCode:**\n\nSTART WITH EASY PROBLEMS:\n1. Two Sum - #1\n2. Reverse Integer - #7\n3. Palindrome Number - #9\n4. Valid Parentheses - #20\n5. Merge Two Sorted Lists - #21\n6. Remove Duplicates from Sorted Array - #26\n7. Remove Element - #27\n8. Implement strStr() - #28\n\nARRAYS & STRINGS:\n9. Search Insert Position - #35\n10. Climbing Stairs - #70\n11. Best Time to Buy and Sell Stock - #121\n12. Contains Duplicate - #217\n13. Valid Anagram - #242\n\n3. Write code on paper first, then on LeetCode\n4. Trace through examples manually\n5. Time complexity is important - aim for O(n) or O(n log n)\n\nAfter mastering Easy problems, move to Medium difficulty. Good luck!",
            "leetcode": "**Recommended LeetCode Problems for Beginners:**\n\n- Remove Duplicates from Sorted Array (#26) - Easy\n- Best Time to Buy and Sell Stock (#121) - Easy\n- Majority Element (#169) - Easy\n- Rotate Array (#189) - Easy\n\nWEEK 5-6 (Linked Lists):\n- Reverse Linked List (#206) - Easy\n- Merge Two Sorted Lists (#21) - Easy\n- Start with Easy difficulty only\n- Focus on understanding, not speed\n- Solve without looking at solutions first."
        }
        for keyword, answer in fallback_responses.items():
            if keyword in question_lower:
                response += answer
                break
        else:
            # Generic response if no match
            response += "I appreciate your question about career development. Here are some tips:\n\n"
            response += "1. Self-Assessment: Understand your strengths, weaknesses, and interests\n"
            response += "2. Research: Explore different careers and their requirements\n"
            response += "3. Skill Building: Invest in learning relevant skills\n"
            response += "4. Networking: Connect with professionals in your desired field\n"
            response += "5. Experience: Gain practical experience through internships and projects\n"
            response += "\nWhat specific aspect of your career path would you like to focus on?"
        return response

def generate_career_insights(career_name):
    """Generate structured career insights via the shared resilient LLM client."""
    try:
        api_key = os.getenv("GROQ_API_KEY", "").strip()
        openai_key = os.getenv("OPENAI_API_KEY", "").strip()
        if not api_key and not openai_key:
            return {
                "career": career_name,
                "insights": (
                    f"Offline Career Overview for {career_name}: "
                    "External AI insights are disabled in offline mode. "
                    "Review core skills, entrance exams, and portfolio projects on the Recommendations page."
                ),
                "source": "OFFLINE_FALLBACK",
            }
        prompt = (
            f"Provide comprehensive career insights for: {career_name}\n\n"
            "Include:\n"
            "1. Job Description - What does this role involve?\n"
            "2. Education Required - Degrees and certifications needed\n"
            "3. Salary Range - Entry, mid, and senior level salaries (in INR for India)\n"
            "4. Growth Prospects - Industry demand and career growth\n"
            "5. Required Skills - Technical and soft skills\n"
            "6. Challenges - Common difficulties in this career\n"
        )
        ai_response = call_llm(
            prompt=prompt,
            system_prompt="You are an expert AI career counselor.",
            max_tokens=1000,
        )
        return {
            "career": career_name,
            "insights": ai_response,
            "source": "LLM",
        }
    except Exception as e:
        _logger.warning("generate_career_insights failed: %s", e)
        return {
            "error": "Failed to generate career insights."
        }