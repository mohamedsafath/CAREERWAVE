import logging
import os

_logger = logging.getLogger(__name__)
def recommend_from_profile(marks10, marks12, skills, interests, achievements):
    """
    Generate recommendations as Google search links for each query (no API required).
    Returns a list of dicts: [{"title": ..., "url": ...}, ...]
    """
    queries = []
    if interests:
        queries.append(interests)
    if skills:
        queries.append(skills)
    if achievements:
        queries.append(achievements)
    if marks10 and marks12:
        queries.append(f"careers for {marks10} 10th and {marks12} 12th marks")
    if not queries:
        queries = ["top career options after 12th"]

    import urllib.parse
    results = []
    for q in queries:
        # Sanitize: strip HTML/script tags and encode properly so user input
        # is never injected raw into a URL (prevents XSS reflection)
        safe_q = q.replace('<', '').replace('>', '').replace('"', '').replace("'", '')
        encoded = urllib.parse.quote_plus(safe_q[:200])
        url = f"https://www.google.com/search?q={encoded}"
        results.append({"title": f"Google Search: {safe_q[:80]}", "url": url})
    return results[:10]
import joblib
import pandas as pd

# Load XGBoost models and LabelEncoders
def load_xgb_models():
    base = os.path.dirname(__file__)
    # Survey model
    survey_model_path = os.path.join(base, 'xgb_recommendation_10000_model.pkl')
    # Overall grade model
    grade_model_path = os.path.join(base, 'xgb_overall_grade_careers_model.pkl')
    survey_model = None
    survey_le = None
    grade_model = None
    grade_le = None
    try:
        survey_bundle = joblib.load(survey_model_path)
        survey_model = survey_bundle['model']
        survey_le = survey_bundle['label_encoder']
    except Exception as e:
        _logger.error("Error loading survey XGBoost or LabelEncoder: %s", e)
    try:
        grade_bundle = joblib.load(grade_model_path)
        grade_model = grade_bundle['model']
        grade_le = grade_bundle['label_encoder']
    except Exception as e:
        _logger.error("Error loading grade XGBoost or LabelEncoder: %s", e)
    return survey_model, survey_le, grade_model, grade_le

survey_model, survey_le, grade_model, grade_le = load_xgb_models()

def load_career_list():
    try:
        # Use absolute path to ensure file is found
        file_path = os.path.join(os.path.dirname(__file__), '..', 'career_list.txt')
        with open(file_path, 'r') as f:
            careers = [line.strip() for line in f if line.strip()]
        if careers:
            return careers
    except Exception as e:
        _logger.error("Error loading career list: %s", e)
    # Fallback to hardcoded list if file missing
    return [
        "Engineer", "Doctor", "Teacher", "Designer", "Accountant", "Business", "Social Worker", "Artist", "Media", "Graphic Designer", "Lawyer", "Pharmacist", "Civil Servant", "Admin", "Farmer", "Sports Coach", "IT Professional", "Nurse", "Chef", "Journalist"
    ]

CAREER_LIST = load_career_list()

def generate_recommendations(category, score_data):
    """
    Deterministic, dataset-informed mapping:
     - category: "STEM", "CREATIVE"/"ARTS", "FINANCE", "MEDICAL"
     - score_data: {score: float, strength: str}
    Returns a dict with guaranteed keys and lists.
    Exams are India-specific competitive exams matched to each career.
    """
    cat_key = category.upper()
    if cat_key == "ARTS":
        cat_key = "CREATIVE"

    # ── Defensive input sanitization ──────────────────────────────────
    # Normalise score: handle None, string, missing
    _raw_score = score_data.get("score")
    try:
        score = float(_raw_score) if _raw_score is not None else 3.0
    except (TypeError, ValueError):
        score = 3.0
    score = max(0.0, min(5.0, score))   # clamp to [0, 5]

    # Normalise answers: handle None, non-numeric values, short/long lists
    raw = score_data.get("answers") or []
    try:
        sanitized = []
        for x in (raw or []):
            try:
                sanitized.append(float(x))
            except (TypeError, ValueError):
                sanitized.append(3.0)   # neutral default for bad values
        answers = sanitized
    except TypeError:
        answers = []   # raw was not iterable (e.g. None with no fallback)
    # ──────────────────────────────────────────────────────────────────

    _logger.debug("Predicted score: %s, answers len=%d", score, len(answers))

    # ── Comprehensive India-specific competitive exam mapping ──
    CAREER_EXAMS = {
        # STEM careers
        "Data Scientist":       ["GATE (CS/DA)", "UGC NET (Computer Science)", "JEE Advanced", "IIT JAM (Mathematical Statistics)", "JEST"],
        "AI Engineer":          ["GATE (CS/AI)", "JEE Advanced", "UGC NET (Computer Science)", "IIT JAM (CS)", "JEST"],
        "Engineer":             ["JEE Main", "JEE Advanced", "BITSAT", "VITEEE", "SRMJEEE", "MET (Manipal)", "COMEDK UGET", "WBJEE", "KCET", "AP EAMCET", "TS EAMCET", "MHT CET", "GATE"],
        "IT Professional":      ["GATE (CS/IT)", "UGC NET (Computer Science)", "NIELIT Exams", "ISRO Scientist Exam", "TCS NQT", "Infosys Certification"],
        "Research Assistant":   ["GATE", "IIT JAM", "CSIR NET", "UGC NET", "JEST", "TIFR Entrance"],
        "IT Support":           ["NIELIT (O/A/B/C Level)", "State Polytechnic Entrance", "ITI Entrance", "JEXPO"],
        "Lab Technician":       ["DMLT Entrance", "State Paramedical Entrance", "JIPMER Paramedical", "AIIMS Paramedical"],
        "Technical Assistant":  ["SSC JE", "DRDO CEPTAM", "ISRO Technical Assistant", "State Polytechnic Entrance", "ITI Entrance"],
        "Doctor":               ["NEET UG", "NEET PG", "AIIMS INI-CET", "JIPMER", "NEET SS"],
        "Pharmacist":           ["GPAT", "NIPER JEE", "State Pharmacy Entrance", "NEET (for Pharm.D)"],
        "Nurse":                ["AIIMS Nursing Entrance", "JIPMER Nursing", "BHU Nursing", "State Nursing Entrance", "RUHS Nursing"],
        "Biotechnologist":      ["GATE (Biotechnology)", "IIT JAM (Biotechnology)", "ICAR AIEEA", "DBT JRF", "CSIR NET (Life Sciences)"],
        "Architect":            ["NATA", "JEE Main (Paper 2 – B.Arch)", "CEED", "GATE (Architecture)"],

        # MEDICAL careers
        "Surgeon":              ["NEET UG", "NEET PG", "NEET SS (Super Specialty)", "INI-CET", "FMGE (for foreign graduates)"],
        "Medical Researcher":   ["ICMR JRF", "DBT JRF", "CSIR NET (Life Sciences)", "GATE (Life Sciences)", "NEET PG", "DST INSPIRE Fellowship"],
        "Physiotherapist":      ["State BPT Entrance", "IPU CET (Physiotherapy)", "CMC Vellore Allied Health Entrance", "AIIMS Paramedical", "JIPMER Paramedical"],
        "Paramedic":            ["State Paramedical Entrance", "AIIMS Paramedical", "JIPMER Paramedical", "DMLT Entrance", "BHU Paramedical Entrance"],

        # CREATIVE / ARTS careers
        "Creative Director":    ["NID DAT (Prelims & Mains)", "NIFT Entrance", "UCEED", "CEED", "PEARL Academy Entrance", "Symbiosis SET (Design)"],
        "Lead Designer":        ["NID DAT", "UCEED", "CEED", "NIFT Entrance", "PEARL Academy Entrance", "MIT DAT (Manipal)"],
        "Artist":               ["NIFT Entrance", "BHU UET (Fine Arts)", "Jamia Millia – Fine Arts Entrance", "JNU Creative Arts Entrance", "FTII Entrance", "NSD Entrance"],
        "Designer":             ["UCEED", "NID DAT", "NIFT Entrance", "CEED", "PEARL Academy Entrance", "Symbiosis SET (Design)", "MIT DAT"],
        "Content Creator":      ["IIMC Entrance", "Symbiosis SET (Media)", "XIC OET (Xavier's Mumbai)", "IPU CET (Mass Communication)", "JMIEEE (Mass Media)", "ACJ Entrance"],
        "Animator":             ["NID DAT", "NIFT Entrance", "MAAC Entrance", "Arena Animation Entrance", "Frameboxx Entrance", "Whistling Woods Entrance"],
        "Junior Designer":      ["NIFT Entrance", "NID DAT", "State Fine Arts Entrance", "UCEED", "BHU UET (Visual Arts)"],
        "Illustrator":          ["BHU UET (Fine Arts)", "NID DAT", "NIFT Entrance", "Jamia Millia Fine Arts", "State Fine Arts Entrance"],
        "Crafts Assistant":     ["NIFT Entrance (Craft)", "State Handicraft Board Exam", "KVIC Artisan Exams", "MSME Skill Certification"],
        "Graphic Designer":     ["NID DAT", "UCEED", "NIFT Entrance", "CEED", "Symbiosis SET (Design)", "PEARL Academy Entrance"],
        "Media":                ["IIMC Entrance", "JMIEEE (Mass Media)", "Symbiosis SET (Media)", "XIC OET", "IPU CET (Mass Communication)", "ACJ Entrance (Asian College of Journalism)"],
        "Journalist":           ["IIMC Entrance", "ACJ Entrance", "Symbiosis SET (Media)", "XIC OET", "IPU CET (Journalism)", "JMIEEE", "Banaras Hindu University – Mass Communication Entrance"],
        "Filmmaker":            ["FTII Entrance (JET)", "Satyajit Ray Film Institute Entrance", "Whistling Woods Entrance", "SRFTI Entrance", "NID DAT (Film & Video)"],
        "Musician":             ["Delhi School of Music Entrance", "KM Music Conservatory Entrance", "Faculty of Music – BHU", "Rabindra Bharati University Music Entrance"],
        "Photographer":         ["AJK MCRC Entrance (Jamia)", "Symbiosis SET (Media)", "Light & Life Academy Entrance", "NID DAT"],
        "Fashion Designer":     ["NIFT Entrance", "NID DAT", "PEARL Academy Entrance", "Symbiosis SET (Design)", "FDDI AIST", "IIFT (Fashion Technology)"],
        "Interior Designer":    ["NATA", "NID DAT", "CEED", "JEE Main Paper 2 (B.Planning)", "UCEED", "AIEED"],
        "Actor / Performer":    ["NSD Entrance (National School of Drama)", "FTII Acting Entrance", "Jamia Millia Acting Entrance", "Film & TV Institute Entrance"],

        # FINANCE / BUSINESS careers
        "Investment Banker":    ["CAT", "XAT", "NMAT", "SNAP", "CFA Level I", "GMAT", "IBPS PO", "SBI PO"],
        "Financial Analyst":    ["CFA (all levels)", "CAT", "FRM", "NISM Certification", "NCFM", "GMAT"],
        "Chartered Accountant": ["CA Foundation", "CA Intermediate", "CA Final", "CMA Foundation"],
        "Accountant":           ["CA Foundation", "CMA Foundation", "ICSI CS Foundation", "CUET (Commerce)", "State-level B.Com Entrance"],
        "Business Analyst":     ["CAT", "XAT", "SNAP", "NMAT", "GMAT", "IIFT Entrance"],
        "Auditor":              ["CA Intermediate", "CA Final", "CMA Intermediate", "ICSI CS Exam", "UPSC (Indian Audit & Accounts Service)"],
        "Accounts Assistant":   ["IBPS Clerk", "SSC CHSL", "SSC CGL", "RRB NTPC", "State PSC Exams"],
        "Clerk":                ["IBPS Clerk", "SBI Clerk", "RRB Office Assistant", "SSC CHSL", "State PSC Clerical Exams"],
        "Teller":               ["IBPS Clerk", "SBI Clerk", "RBI Assistant", "RRB Office Assistant"],
        "Business":             ["CAT", "XAT", "SNAP", "NMAT", "IIFT Entrance", "GMAT", "MAT"],
        "Entrepreneur":         ["CAT", "GMAT", "IIFT Entrance", "XAT", "CUET (Commerce/Management)"],
        "Economist":            ["ISI Admission Test", "DSE Entrance (Delhi School of Economics)", "JNU Entrance (Economics)", "IIT JAM (Economics)", "UGC NET (Economics)", "UPSC (Indian Economic Service – IES)"],
        "Insurance Professional": ["IRDA Certification", "IBPS SO", "LIC AAO", "NIACL AO", "Actuarial Science CT Series"],
        "Tax Consultant":       ["CA Foundation", "CA Final", "CMA Exam", "ICSI CS Exam", "CUET (Commerce)"],
        "Banker":               ["IBPS PO", "SBI PO", "RBI Grade B", "NABARD Grade A", "IBPS SO", "SBI SO"],

        # GENERAL / CROSS-DOMAIN careers
        "Teacher":              ["CTET", "State TET", "UGC NET", "KVS PGT/TGT", "NVS PGT/TGT", "DSSSB TGT/PGT"],
        "Lawyer":               ["CLAT", "AILET", "LSAT India", "MH CET Law", "DU LLB Entrance", "BHU UET (Law)", "Judiciary Exams"],
        "Civil Servant":        ["UPSC CSE (Prelims, Mains, Interview)", "State PSC", "SSC CGL", "IBPS PO", "RBI Grade B"],
        "Social Worker":        ["TISS BAT", "JNU Entrance (Social Work)", "BHU UET (Social Work)", "DU Entrance (BSW/MSW)", "UGC NET (Social Work)"],
        "Admin":                ["SSC CGL", "SSC CHSL", "State PSC", "UPSC CAPF", "RRB NTPC"],
        "Sports Coach":         ["SAI Entrance", "NIS Patiala Entrance", "BPEd / MPEd Entrance", "State Sports Authority Exam", "UGC NET (Physical Education)"],
        "Chef":                 ["IHM NCHMCT JEE", "AIMA UGAT (Hospitality)", "PUTHAT", "State Hotel Management Entrance"],
        "Farmer":               ["ICAR AIEEA (UG/PG)", "State Agriculture University Entrance", "IARI Entrance", "ASRB NET (Agricultural Sciences)"],
    }

    # ── Comprehensive India-specific best colleges per career ──
    CAREER_COLLEGES = {
        # ─── STEM careers ───
        "Data Scientist": [
            "IIT Madras – B.Tech/M.Tech (Data Science)",
            "IISc Bangalore – M.Tech (Computational & Data Science)",
            "IIT Hyderabad – B.Tech (AI & Data Science)",
            "Sathyabama Institute of Science and Technology – B.Tech (CSE – Data Science)",
            "VIT Vellore – B.Tech (CSE – Data Science)",
            "SRM Institute of Science and Technology – B.Tech (Data Science)",
            "BITS Pilani – M.Sc (Mathematics) / M.E. (CS)",
            "IIIT Hyderabad – M.Tech (Machine Learning)",
            "MIT Manipal – B.Tech (Data Science & Engineering)",
            "ISI Kolkata – B.Stat / M.Stat",
        ],
        "AI Engineer": [
            "IIT Bombay – B.Tech (CSE – AI/ML)",
            "IIT Delhi – B.Tech (CSE) / M.Tech (AI)",
            "IIT Hyderabad – B.Tech (Artificial Intelligence)",
            "IISc Bangalore – B.S. (Research) / M.Tech",
            "Sathyabama Institute of Science and Technology – B.Tech (AI & ML)",
            "VIT Vellore – B.Tech (CSE – AI & ML)",
            "SRM Institute of Science and Technology – B.Tech (AI & ML)",
            "IIIT Hyderabad – B.Tech (CSD) / M.Tech",
            "MIT Manipal – B.Tech (Artificial Intelligence)",
            "BITS Pilani – B.E. (Computer Science)",
        ],
        "Engineer": [
            "IIT Bombay", "IIT Delhi", "IIT Madras", "IIT Kanpur", "IIT Kharagpur",
            "NIT Trichy", "NIT Surathkal", "NIT Warangal",
            "BITS Pilani", "BITS Hyderabad", "BITS Goa",
            "Sathyabama Institute of Science and Technology",
            "VIT Vellore", "VIT Chennai",
            "SRM Institute of Science and Technology",
            "MIT Manipal (MAHE)",
            "CIT Coimbatore (Coimbatore Institute of Technology)",
            "PSG College of Technology, Coimbatore",
            "RVCE Bangalore",
            "Thapar Institute of Engineering, Patiala",
        ],
        "IT Professional": [
            "IIT Bombay – B.Tech (CSE)",
            "IIT Delhi – B.Tech (CSE)",
            "IIIT Hyderabad – B.Tech (IT)",
            "NIT Trichy – B.Tech (CSE/IT)",
            "Sathyabama Institute of Science and Technology – B.Tech (IT)",
            "VIT Vellore – B.Tech (IT)",
            "SRM Institute of Science and Technology – B.Tech (IT)",
            "MIT Manipal – B.Tech (IT)",
            "BITS Pilani – B.E. (CS)",
            "Anna University – CEG, Chennai",
        ],
        "Research Assistant": [
            "IISc Bangalore",
            "IIT Bombay – Research Programs",
            "IIT Madras – Research Park",
            "TIFR Mumbai",
            "IIIT Hyderabad – Research Centre",
            "Sathyabama Institute of Science and Technology – R&D",
            "VIT Vellore – Research Programs",
            "JNU Delhi – School of Sciences",
            "IISER Pune / Mohali / Kolkata",
            "NISER Bhubaneswar",
        ],
        "IT Support": [
            "State Polytechnics (Any State)",
            "Government ITIs",
            "Sathyabama Institute of Science and Technology – Diploma Programs",
            "VIT Vellore – B.Tech (IT)",
            "Amity University – B.Tech (IT)",
            "NIELIT Centres – O/A/B/C Level",
            "Anna University Affiliated Polytechnics",
            "MIT Manipal – B.Tech (IT)",
        ],
        "Lab Technician": [
            "AIIMS Delhi – DMLT",
            "CMC Vellore – Paramedical Sciences",
            "JIPMER Puducherry – Lab Technology",
            "Sathyabama Institute of Science and Technology – B.Sc (MLT)",
            "SRM Institute of Science and Technology – B.Sc (MLT)",
            "Manipal College of Health Professions – DMLT/B.Sc MLT",
            "PGIMER Chandigarh – Paramedical",
            "State Paramedical Institutes",
        ],
        "Technical Assistant": [
            "Government Polytechnics (State-level)",
            "Government ITIs",
            "Sathyabama Institute of Science and Technology – Diploma/B.Tech",
            "VIT Vellore – B.Tech",
            "PSG Polytechnic, Coimbatore",
            "Anna University Affiliated Polytechnics",
            "NIELIT Centres",
            "CIT Coimbatore",
        ],

        # ─── MEDICAL careers ───
        "Doctor": [
            "AIIMS Delhi", "AIIMS Jodhpur", "AIIMS Bhopal",
            "CMC Vellore – MBBS/MD",
            "JIPMER Puducherry",
            "MAMC Delhi (Maulana Azad Medical College)",
            "KEM Hospital & Seth GS Medical College, Mumbai",
            "AFMC Pune (Armed Forces Medical College)",
            "Grant Medical College, Mumbai",
            "Madras Medical College, Chennai",
            "Sathyabama Institute of Science and Technology – Medical Sciences",
            "SRM Medical College Hospital & Research Centre",
            "Kasturba Medical College, Manipal (MAHE)",
        ],
        "Surgeon": [
            "AIIMS Delhi – MS / M.Ch Programs",
            "CMC Vellore – MS (General Surgery)",
            "JIPMER Puducherry – MS Surgery",
            "PGIMER Chandigarh – MS / M.Ch",
            "MAMC Delhi",
            "KEM Mumbai – MS Surgery",
            "AFMC Pune",
            "Sathyabama Institute of Science and Technology – Medical Sciences",
            "SRM Medical College",
            "Kasturba Medical College, Manipal",
            "King George's Medical University, Lucknow",
        ],
        "Medical Researcher": [
            "AIIMS Delhi – Research Programs",
            "IISc Bangalore – Biomedical Research",
            "CMC Vellore – Research Wing",
            "ICMR Labs (National Institute of Virology, NARI, etc.)",
            "JIPMER Puducherry – Research",
            "PGIMER Chandigarh",
            "NIMHANS Bangalore",
            "Sathyabama Institute of Science and Technology – Biomedical Research",
            "SRM Institute – Research Park",
            "TIFR Mumbai – Biological Sciences",
            "NCBS Bangalore (National Centre for Biological Sciences)",
        ],
        "Pharmacist": [
            "NIPER Mohali (National Institute of Pharmaceutical Education & Research)",
            "NIPER Hyderabad", "NIPER Ahmedabad",
            "ICT Mumbai (Institute of Chemical Technology)",
            "Jamia Hamdard – Faculty of Pharmacy",
            "Manipal College of Pharmaceutical Sciences (MAHE)",
            "Sathyabama Institute of Science and Technology – B.Pharm",
            "SRM College of Pharmacy",
            "VIT (School of Biosciences) – B.Pharm",
            "BITS Pilani – B.Pharm / M.Pharm",
            "JSS College of Pharmacy, Mysuru & Ooty",
        ],
        "Physiotherapist": [
            "CMC Vellore – BPT / MPT",
            "AIIMS Delhi – Physiotherapy",
            "JIPMER Puducherry – Physiotherapy",
            "Sathyabama Institute of Science and Technology – BPT",
            "SRM College of Physiotherapy",
            "Manipal College of Health Professions – BPT",
            "KMC Mangalore (MAHE) – Physiotherapy",
            "ISIC Delhi (Indian Spinal Injuries Centre)",
            "SVNIRTAR Cuttack",
            "Jamia Millia Islamia – Physiotherapy",
        ],
        "Biotechnologist": [
            "IIT Delhi – B.Tech (Biotechnology)",
            "IIT Madras – B.Tech (Biotech)",
            "IISc Bangalore – B.S./M.Sc (Biological Sciences)",
            "JNU Delhi – School of Biotechnology",
            "Sathyabama Institute of Science and Technology – B.Tech (Biotech)",
            "VIT Vellore – B.Tech (Biotechnology)",
            "SRM Institute of Science and Technology – B.Tech (Biotech)",
            "Anna University – Centre for Biotechnology",
            "BITS Pilani – M.Sc (Biotechnology)",
            "Manipal Institute of Technology – B.Tech (Biotech)",
        ],
        "Nurse": [
            "AIIMS Delhi – B.Sc Nursing",
            "CMC Vellore – B.Sc Nursing",
            "JIPMER Puducherry – B.Sc Nursing",
            "RAK College of Nursing, Delhi",
            "PGIMER Chandigarh – Nursing",
            "Sathyabama Institute of Science and Technology – Nursing Programs",
            "SRM College of Nursing",
            "Manipal College of Nursing (MAHE)",
            "AFMC Pune – B.Sc Nursing",
            "BHU – Institute of Medical Sciences (Nursing)",
        ],
        "Paramedic": [
            "AIIMS Delhi – Paramedical Courses",
            "JIPMER Puducherry – Paramedical",
            "CMC Vellore – Paramedical Sciences",
            "Sathyabama Institute of Science and Technology – Paramedical",
            "SRM Institute – Paramedical Sciences",
            "PGIMER Chandigarh – Paramedical",
            "BHU Varanasi – Paramedical",
            "State Paramedical Institutes",
        ],

        # ─── CREATIVE / ARTS careers ───
        "Creative Director": [
            "NID Ahmedabad (National Institute of Design)",
            "NIFT Delhi (National Institute of Fashion Technology)",
            "IDC School of Design, IIT Bombay",
            "Srishti Manipal Institute of Art, Design & Technology",
            "Sathyabama Institute of Science and Technology – Design Programs",
            "VIT Vellore – B.Des",
            "SRM Institute – School of Media",
            "PEARL Academy – Delhi / Mumbai",
            "MIT Institute of Design, Pune",
            "Symbiosis Institute of Design, Pune",
        ],
        "Lead Designer": [
            "NID Ahmedabad", "NID Bangalore", "NID Gandhinagar",
            "IDC, IIT Bombay – M.Des",
            "UCEED – IIT Bombay / IIT Guwahati",
            "Sathyabama Institute of Science and Technology – Design",
            "VIT Vellore – B.Des",
            "SRM Institute – School of Design",
            "PEARL Academy",
            "MIT Institute of Design, Pune",
        ],
        "Artist": [
            "Faculty of Fine Arts, MSU Baroda",
            "Sir JJ School of Art, Mumbai",
            "Government College of Fine Arts, Chennai",
            "BHU – Faculty of Visual Arts",
            "Jamia Millia Islamia – Fine Arts",
            "Kala Bhavana, Visva Bharati, Santiniketan",
            "Sathyabama Institute of Science and Technology – Visual Arts",
            "VIT Vellore – Design Programs",
            "SRM Institute – Media & Communication",
            "College of Art, Delhi",
        ],
        "Designer": [
            "NID Ahmedabad", "NID Bangalore",
            "NIFT – All India Campuses",
            "IDC, IIT Bombay",
            "Sathyabama Institute of Science and Technology – B.Des",
            "VIT Vellore – B.Des",
            "SRM Institute – School of Design",
            "PEARL Academy – Delhi / Mumbai / Bangalore",
            "Symbiosis Institute of Design, Pune",
            "MIT Institute of Design, Pune",
        ],
        "Content Creator": [
            "IIMC Delhi (Indian Institute of Mass Communication)",
            "Symbiosis Institute of Media & Communication, Pune",
            "AJK MCRC, Jamia Millia Islamia",
            "Xavier's Institute of Communications, Mumbai",
            "ACJ – Asian College of Journalism, Chennai",
            "Sathyabama Institute of Science and Technology – Media Studies",
            "VIT Vellore – Media Programs",
            "SRM Institute – School of Media",
            "Christ University – Media Studies",
            "Manipal Institute of Communication (MAHE)",
        ],
        "Animator": [
            "NID Ahmedabad – Animation Film Design",
            "IDC, IIT Bombay – Animation",
            "Sathyabama Institute of Science and Technology – Animation",
            "VIT Vellore – B.Des (Animation)",
            "SRM Institute – Animation & VFX",
            "Whistling Woods International, Mumbai",
            "MAAC (Maya Academy) – All India",
            "Arena Animation – All India",
            "Toonz Academy, Trivandrum",
            "DSK Supinfocom, Pune",
        ],
        "Junior Designer": [
            "NIFT – All India Campuses",
            "NID Ahmedabad",
            "Sathyabama Institute of Science and Technology – Design",
            "VIT Vellore – B.Des",
            "SRM Institute – Design Programs",
            "PEARL Academy",
            "State Fine Arts Colleges",
            "MIT Institute of Design, Pune",
        ],
        "Illustrator": [
            "NID Ahmedabad – Graphic Design",
            "Sir JJ School of Art, Mumbai",
            "BHU – Faculty of Visual Arts",
            "Government College of Fine Arts, Chennai",
            "Sathyabama Institute of Science and Technology – Visual Arts",
            "VIT Vellore – Design Programs",
            "Srishti Manipal Institute",
            "College of Art, Delhi",
        ],
        "Crafts Assistant": [
            "NIFT – All India Campuses (Craft / Textile)",
            "NID – Craft Design Programs",
            "Sathyabama Institute of Science and Technology",
            "Weavers Service Centres (Ministry of Textiles)",
            "State Handicraft Development Corporations",
            "Indian Institute of Crafts & Design, Jaipur",
        ],
        "Graphic Designer": [
            "NID Ahmedabad – Graphic Design",
            "IDC, IIT Bombay",
            "NIFT – Communication Design",
            "Sathyabama Institute of Science and Technology – B.Des",
            "VIT Vellore – B.Des (Graphic Design)",
            "SRM Institute – Design",
            "PEARL Academy",
            "Symbiosis Institute of Design, Pune",
            "MIT Institute of Design, Pune",
            "Srishti Manipal Institute",
        ],
        "Media": [
            "IIMC Delhi", "IIMC Regional Centres",
            "Symbiosis Institute of Media & Communication, Pune",
            "AJK MCRC, Jamia Millia Islamia",
            "Sathyabama Institute of Science and Technology – Media",
            "SRM Institute – School of Media",
            "VIT Vellore – Media Programs",
            "Xavier's Institute of Communications, Mumbai",
            "Christ University – Media Studies",
            "Manipal Institute of Communication (MAHE)",
        ],
        "Journalist": [
            "IIMC Delhi",
            "ACJ – Asian College of Journalism, Chennai",
            "Symbiosis Institute of Media & Communication, Pune",
            "AJK MCRC, Jamia Millia Islamia",
            "Xavier's Institute of Communications, Mumbai",
            "Sathyabama Institute of Science and Technology – Journalism",
            "SRM Institute – Media",
            "VIT Vellore – Media Programs",
            "BHU – Dept of Mass Communication",
            "Manipal Institute of Communication (MAHE)",
        ],
        "Filmmaker": [
            "FTII Pune (Film and Television Institute of India)",
            "Satyajit Ray Film & TV Institute, Kolkata",
            "Whistling Woods International, Mumbai",
            "L.V. Prasad Film & TV Academy, Chennai",
            "NID Ahmedabad – Film & Video",
            "Sathyabama Institute of Science and Technology – Film Studies",
            "SRM Institute – Media & Film",
            "Jamia Millia Islamia – AJK MCRC",
            "Annapurna College of Film & Media, Hyderabad",
            "Zee Institute of Media Arts, Mumbai",
        ],
        "Musician": [
            "Faculty of Performing Arts, BHU",
            "KM Music Conservatory, Chennai (A.R. Rahman)",
            "Delhi School of Music",
            "Rabindra Bharati University, Kolkata",
            "Sathyabama Institute of Science and Technology – Performing Arts",
            "SRM Institute – Performing Arts",
            "Gandharva Mahavidyalaya, Delhi / Mumbai",
            "Swathi Thirunal College of Music, Thiruvananthapuram",
            "University of Mumbai – Dept of Music",
        ],
        "Photographer": [
            "AJK MCRC, Jamia Millia Islamia",
            "Light & Life Academy, Ooty",
            "Sri Aurobindo Centre for Arts & Communication, Delhi",
            "Symbiosis Institute of Media & Communication",
            "Sathyabama Institute of Science and Technology – Media",
            "VIT Vellore – Media Programs",
            "NID Ahmedabad – Photography Design",
            "Pathshala South Asian Media Institute, Dhaka",
            "Asian Academy of Film & Television, Noida",
        ],
        "Fashion Designer": [
            "NIFT Delhi", "NIFT Mumbai", "NIFT Bangalore", "NIFT Chennai",
            "NID Ahmedabad – Textile / Apparel Design",
            "Sathyabama Institute of Science and Technology – Fashion Design",
            "VIT Vellore – Fashion Technology",
            "SRM Institute – Fashion Design",
            "PEARL Academy – Delhi / Mumbai / Jaipur",
            "Symbiosis Institute of Design, Pune",
            "FDDI Noida (Footwear Design & Development Institute)",
        ],
        "Interior Designer": [
            "CEPT University, Ahmedabad",
            "SPA Delhi (School of Planning & Architecture)",
            "NID Ahmedabad – Space Design",
            "Sir JJ College of Architecture, Mumbai",
            "Sathyabama Institute of Science and Technology – Interior Design",
            "VIT Vellore – B.Des (Interior)",
            "SRM Institute – Interior Design",
            "MIT Institute of Design, Pune",
            "Lovely Professional University – Interior Design",
            "Manipal University – Interior Architecture",
        ],
        "Actor / Performer": [
            "NSD Delhi (National School of Drama)",
            "FTII Pune – Acting Course",
            "Jamia Millia Islamia – Acting / Theatre",
            "Sathyabama Institute of Science and Technology – Performing Arts",
            "Whistling Woods International, Mumbai",
            "Barry John Acting Studio, Delhi / Mumbai",
            "Anupam Kher's Actor Prepares, Mumbai",
            "Film & TV Institute – Acting Programs",
        ],

        # ─── FINANCE / BUSINESS careers ───
        "Investment Banker": [
            "IIM Ahmedabad", "IIM Bangalore", "IIM Calcutta",
            "IIM Lucknow", "IIM Kozhikode",
            "FMS Delhi (Faculty of Management Studies)",
            "XLRI Jamshedpur",
            "Sathyabama Institute of Science and Technology – MBA (Finance)",
            "VIT Vellore – VIT Business School",
            "SRM Institute – School of Management",
            "IIFT Delhi (Indian Institute of Foreign Trade)",
            "SP Jain Institute of Management, Mumbai",
            "MDI Gurgaon",
        ],
        "Financial Analyst": [
            "IIM Ahmedabad", "IIM Bangalore", "IIM Calcutta",
            "SRCC Delhi – B.Com (Hons)",
            "Sathyabama Institute of Science and Technology – B.Com / MBA Finance",
            "VIT Vellore – VIT Business School",
            "SRM Institute – MBA Finance",
            "NMIMS Mumbai – School of Business Management",
            "Christ University Bangalore – B.Com / BBA",
            "Loyola College, Chennai – B.Com",
            "St. Xavier's College, Mumbai / Kolkata",
        ],
        "Chartered Accountant": [
            "ICAI (Institute of Chartered Accountants of India) – All India",
            "SRCC Delhi", "Hindu College Delhi",
            "St. Xavier's College, Kolkata / Mumbai",
            "Sathyabama Institute of Science and Technology – B.Com",
            "VIT Vellore – Commerce Programs",
            "SRM Institute – Commerce",
            "Christ University Bangalore",
            "Loyola College, Chennai",
            "Narsee Monjee College, Mumbai",
            "Madras Christian College, Chennai",
        ],
        "Accountant": [
            "SRCC Delhi", "Hindu College Delhi",
            "St. Xavier's College, Mumbai / Kolkata",
            "Sathyabama Institute of Science and Technology – B.Com",
            "VIT Vellore – B.Com / Commerce",
            "SRM Institute – Commerce",
            "Christ University Bangalore – B.Com",
            "Loyola College, Chennai",
            "Presidency College, Chennai",
            "Stella Maris College, Chennai",
        ],
        "Business Analyst": [
            "IIM Ahmedabad", "IIM Bangalore", "IIM Calcutta",
            "ISB Hyderabad (Indian School of Business)",
            "XLRI Jamshedpur",
            "Sathyabama Institute of Science and Technology – MBA / BBA",
            "VIT Vellore – VIT Business School",
            "SRM Institute – School of Management",
            "NMIMS Mumbai",
            "BITS Pilani – MBA / M.Sc Economics",
            "SP Jain Mumbai",
        ],
        "Auditor": [
            "ICAI – Articleship & CA Programs",
            "SRCC Delhi", "Hindu College Delhi",
            "Sathyabama Institute of Science and Technology – B.Com",
            "VIT Vellore – Commerce",
            "SRM Institute – Commerce / BBA",
            "Christ University Bangalore",
            "St. Xavier's College, Mumbai / Kolkata",
            "Loyola College, Chennai",
            "Narsee Monjee College, Mumbai",
        ],
        "Accounts Assistant": [
            "State Commerce Colleges",
            "Sathyabama Institute of Science and Technology – B.Com",
            "VIT Vellore – Commerce Programs",
            "SRM Institute – Commerce",
            "Loyola College, Chennai",
            "Presidency College, Chennai",
            "Regional Community Colleges",
        ],
        "Clerk": [
            "State Commerce / Arts Colleges",
            "Sathyabama Institute of Science and Technology – B.Com / BBA",
            "VIT Vellore – UG Programs",
            "SRM Institute – UG Programs",
            "IGNOU – Distance Education",
            "Regional Degree Colleges",
        ],
        "Teller": [
            "State Commerce Colleges",
            "Sathyabama Institute of Science and Technology – B.Com",
            "VIT Vellore – Commerce",
            "IGNOU – Distance Programs",
            "Regional Degree Colleges",
        ],
        "Business": [
            "IIM Ahmedabad", "IIM Bangalore", "IIM Calcutta",
            "FMS Delhi",
            "Sathyabama Institute of Science and Technology – MBA / BBA",
            "VIT Vellore – VIT Business School",
            "SRM Institute – School of Management",
            "XLRI Jamshedpur",
            "NMIMS Mumbai",
            "Christ University Bangalore – BBA / MBA",
        ],
        "Entrepreneur": [
            "IIM Ahmedabad – PGP / NSRCEL Incubator",
            "IIM Bangalore – NSRCEL",
            "ISB Hyderabad",
            "IIT Bombay – SINE Incubator",
            "Sathyabama Institute of Science and Technology – Technology Business Incubator",
            "VIT Vellore – TBI Incubator",
            "SRM Institute – Entrepreneurship Cell",
            "BITS Pilani – Centre for Entrepreneurial Leadership",
            "Startup Incubation – T-Hub Hyderabad",
            "Amity University – Entrepreneurship Programs",
        ],
        "Economist": [
            "Delhi School of Economics (DSE), University of Delhi",
            "ISI Kolkata (Indian Statistical Institute)",
            "JNU Delhi – Centre for Economic Studies",
            "Gokhale Institute of Politics & Economics, Pune",
            "IGIDR Mumbai (Indira Gandhi Institute of Development Research)",
            "Sathyabama Institute of Science and Technology – Economics Programs",
            "VIT Vellore – Economics",
            "Madras School of Economics, Chennai",
            "Presidency University, Kolkata",
            "St. Stephen's College, Delhi",
        ],
        "Insurance Professional": [
            "National Insurance Academy, Pune",
            "IRDA Licensed Institutions",
            "Sathyabama Institute of Science and Technology – Insurance / Actuarial",
            "VIT Vellore – Commerce / Insurance",
            "SRM Institute – BBA / Insurance",
            "Christ University – Insurance & Risk Management",
            "Amity University – Insurance Programs",
            "ICFAI Business School",
        ],
        "Tax Consultant": [
            "ICAI – CA Programs (Tax Specialization)",
            "SRCC Delhi", "Hindu College Delhi",
            "Sathyabama Institute of Science and Technology – B.Com / M.Com (Tax)",
            "VIT Vellore – Commerce",
            "SRM Institute – Commerce / MBA Tax",
            "NALSAR Hyderabad – Tax Law",
            "GNLU Gandhinagar – Tax Law",
            "Christ University Bangalore – M.Com (Taxation)",
            "Loyola College, Chennai",
        ],
        "Banker": [
            "SRCC Delhi – B.Com (Hons)",
            "IIM Ahmedabad / Bangalore / Calcutta – MBA Banking",
            "NIBM Pune (National Institute of Bank Management)",
            "Sathyabama Institute of Science and Technology – BBA / MBA (Banking)",
            "VIT Vellore – VIT Business School",
            "SRM Institute – MBA Finance & Banking",
            "IIBF (Indian Institute of Banking & Finance) – Certifications",
            "Xavier's College, Mumbai – B.Com",
            "Loyola College, Chennai",
            "Christ University Bangalore – BBA Banking",
        ],

        # ─── GENERAL / CROSS-DOMAIN careers ───
        "Teacher": [
            "NCERT / RIE Institutes – B.Ed / M.Ed",
            "Lady Irwin College, Delhi – B.Ed",
            "Jamia Millia Islamia – Faculty of Education",
            "BHU – Faculty of Education",
            "Sathyabama Institute of Science and Technology – B.Ed",
            "VIT Vellore – B.Ed Programs",
            "Christ University – B.Ed",
            "IGNOU – B.Ed (Distance)",
            "CIE Delhi (Central Institute of Education)",
            "Regional Institute of Education – NCERT Campuses",
        ],
        "Lawyer": [
            "NLSIU Bangalore (National Law School of India)",
            "NALSAR Hyderabad",
            "NUJS Kolkata (WB National University of Juridical Sciences)",
            "NLU Delhi",
            "GNLU Gandhinagar",
            "Sathyabama Institute of Science and Technology – Law Programs",
            "VIT Vellore – VIT School of Law",
            "SRM Institute – School of Law",
            "Faculty of Law, University of Delhi",
            "ILS Law College, Pune",
            "Symbiosis Law School, Pune",
        ],
        "Civil Servant": [
            "LBSNAA Mussoorie (Lal Bahadur Shastri National Academy – Training)",
            "Jawaharlal Nehru University (JNU) – Humanities / Social Sciences",
            "Delhi University – Hindu College / St. Stephen's",
            "Jamia Millia Islamia",
            "Sathyabama Institute of Science and Technology – UG Programs",
            "VIT Vellore – UG Programs",
            "Panjab University, Chandigarh",
            "Loyola College, Chennai",
            "Presidency University, Kolkata",
            "IGNOU – Public Administration",
        ],
        "Social Worker": [
            "TISS Mumbai (Tata Institute of Social Sciences)",
            "TISS Tuljapur / Guwahati / Hyderabad",
            "JNU Delhi – School of Social Work",
            "Delhi University – Dept of Social Work",
            "Sathyabama Institute of Science and Technology – Social Work",
            "VIT Vellore – Social Work Programs",
            "BHU – Faculty of Social Sciences",
            "Loyola College, Chennai – MSW",
            "Christ University Bangalore – Social Work",
            "Madras School of Social Work, Chennai",
        ],
        "Admin": [
            "University of Delhi – BA Programs",
            "JNU Delhi", "BHU Varanasi",
            "Sathyabama Institute of Science and Technology – BBA / BA",
            "VIT Vellore – UG / Management Programs",
            "SRM Institute – BBA / Management",
            "IGNOU – BA / Public Administration",
            "State Government Colleges",
            "Loyola College, Chennai",
        ],
        "Sports Coach": [
            "LNIPE Gwalior (Laxmibai National Institute of Physical Education)",
            "NIS Patiala (Netaji Subhas National Institute of Sports)",
            "SAI Training Centres",
            "Sathyabama Institute of Science and Technology – Physical Education",
            "VIT Vellore – Sports Programs",
            "Amity University – Physical Education",
            "BHU – Faculty of Physical Education",
            "Guru Nanak Dev University, Amritsar – Sports Science",
        ],
        "Chef": [
            "IHM Mumbai (Institute of Hotel Management)",
            "IHM Delhi – Pusa",
            "IHM Chennai",
            "IHM Bangalore",
            "Sathyabama Institute of Science and Technology – Hotel Management",
            "VIT Vellore – Hotel Management",
            "SRM Institute – Hotel Management",
            "Welcomgroup Graduate School of Hotel Administration, Manipal",
            "Christ University – Hotel Management",
            "Amity University – Culinary Arts",
        ],
        "Farmer": [
            "IARI Delhi (Indian Agricultural Research Institute)",
            "TNAU Coimbatore (Tamil Nadu Agricultural University)",
            "PAU Ludhiana (Punjab Agricultural University)",
            "UAS Bangalore (University of Agricultural Sciences)",
            "Sathyabama Institute of Science and Technology – Agriculture Programs",
            "SRM Institute – Agricultural Sciences",
            "GBPUAT Pantnagar",
            "Anand Agricultural University, Gujarat",
            "OUAT Bhubaneswar",
            "ICAR Deemed Universities",
        ],
        "Architect": [
            "SPA Delhi (School of Planning & Architecture)",
            "IIT Kharagpur – B.Arch",
            "IIT Roorkee – B.Arch",
            "CEPT University, Ahmedabad",
            "Sir JJ College of Architecture, Mumbai",
            "NIT Trichy – B.Arch",
            "Sathyabama Institute of Science and Technology – B.Arch",
            "VIT Vellore – Architecture",
            "SRM Institute – Architecture",
            "MIT Manipal – B.Arch",
            "Chandigarh College of Architecture",
        ],
    }

    # ── Comprehensive required skills per career ──
    CAREER_SKILLS = {
        # ─── STEM careers ───
        "Data Scientist": [
            "Python / R Programming", "Machine Learning & Deep Learning", "Statistics & Probability",
            "Data Visualization (Matplotlib, Tableau, Power BI)", "SQL & Database Management",
            "Big Data Tools (Spark, Hadoop)", "Natural Language Processing (NLP)",
            "Feature Engineering", "Mathematics (Linear Algebra, Calculus)",
            "Communication & Data Storytelling",
        ],
        "AI Engineer": [
            "Python / C++ Programming", "Deep Learning (TensorFlow, PyTorch)",
            "Machine Learning Algorithms", "Computer Vision", "Natural Language Processing",
            "Cloud Platforms (AWS, GCP, Azure)", "MLOps & Model Deployment",
            "Mathematics (Linear Algebra, Probability)", "Data Structures & Algorithms",
            "Research Paper Reading & Implementation",
        ],
        "Engineer": [
            "Mathematics & Physics Fundamentals", "Problem Solving & Analytical Thinking",
            "Programming (C/C++/Python)", "CAD/CAM Software", "Technical Drawing & Design",
            "Project Management", "Teamwork & Communication",
            "Domain-Specific Knowledge (Mechanical/Civil/Electrical/etc.)",
            "Quality Control & Testing", "Critical Thinking",
        ],
        "IT Professional": [
            "Programming Languages (Java, Python, JavaScript)", "Web Development (HTML, CSS, React/Angular)",
            "Database Management (SQL, MongoDB)", "Cloud Computing (AWS, Azure)",
            "Networking & Cybersecurity Basics", "Version Control (Git)",
            "Operating Systems (Linux, Windows)", "Agile & DevOps Practices",
            "API Development & Integration", "Problem Solving & Debugging",
        ],
        "Research Assistant": [
            "Research Methodology & Scientific Writing", "Statistical Analysis (SPSS, R, Python)",
            "Literature Review & Critical Analysis", "Laboratory Techniques",
            "Data Collection & Documentation", "Academic Writing & LaTeX",
            "Presentation Skills", "Attention to Detail",
            "Domain-Specific Knowledge", "Collaboration & Teamwork",
        ],
        "IT Support": [
            "Hardware Troubleshooting & Repair", "Operating System Installation & Configuration",
            "Networking Basics (TCP/IP, DNS, DHCP)", "Help Desk & Ticketing Systems",
            "Basic Scripting (Bash, PowerShell)", "Printer/Scanner Setup & Maintenance",
            "Antivirus & Malware Removal", "Customer Service & Communication",
            "Active Directory & User Management", "Remote Desktop Support",
        ],
        "Lab Technician": [
            "Laboratory Safety Protocols", "Sample Collection & Processing",
            "Microscopy & Staining Techniques", "Biochemistry & Hematology Tests",
            "Lab Equipment Operation & Calibration", "Quality Control & Documentation",
            "Microbiology Techniques", "Blood Banking Basics",
            "Attention to Detail & Accuracy", "Infection Control Practices",
        ],
        "Technical Assistant": [
            "Basic Electronics & Electrical Skills", "Instrument Calibration & Maintenance",
            "Technical Documentation", "Workshop Tools & Equipment Handling",
            "Reading Technical Drawings & Schematics", "Safety Protocols",
            "Computer Literacy (MS Office)", "Inventory Management",
            "Teamwork & Communication", "Report Writing",
        ],

        # ─── MEDICAL careers ───
        "Doctor": [
            "Clinical Diagnosis & Patient Assessment", "Anatomy, Physiology & Pathology",
            "Pharmacology & Prescription", "Patient Communication & Counseling",
            "Emergency & Critical Care", "Medical Ethics & Professionalism",
            "Surgery Basics & Clinical Procedures", "Medical Research & Evidence-Based Medicine",
            "Teamwork & Multidisciplinary Collaboration", "Continuous Medical Education (CME)",
        ],
        "Surgeon": [
            "Surgical Techniques & Operative Skills", "Anatomy & Surgical Anatomy",
            "Pre-operative & Post-operative Care", "Emergency Trauma Management",
            "Minimally Invasive Surgery / Laparoscopy", "Anesthesia Basics",
            "Patient Assessment & Decision Making", "Hand-Eye Coordination & Precision",
            "Medical Ethics & Patient Safety", "Research & Surgical Innovation",
        ],
        "Medical Researcher": [
            "Research Methodology & Experimental Design", "Biostatistics & Data Analysis",
            "Molecular Biology & Genetics", "Clinical Trial Design & Execution",
            "Scientific Writing & Publication", "Laboratory Techniques (PCR, ELISA, etc.)",
            "Bioinformatics & Computational Biology", "Ethics in Research (IRB/IEC)",
            "Grant Writing & Funding Applications", "Literature Review & Critical Appraisal",
        ],
        "Pharmacist": [
            "Pharmacology & Drug Interactions", "Pharmaceutical Chemistry",
            "Drug Dispensing & Compounding", "Patient Counseling & Medication Management",
            "Pharmacovigilance & Drug Safety", "Hospital & Clinical Pharmacy",
            "Pharmaceutical Quality Control", "Drug Regulatory Affairs",
            "Inventory & Supply Chain Management", "Communication & Ethics",
        ],
        "Physiotherapist": [
            "Human Anatomy & Musculoskeletal System", "Therapeutic Exercise & Rehabilitation",
            "Electrotherapy & Modalities", "Manual Therapy Techniques",
            "Patient Assessment & Diagnosis", "Sports Injury Management",
            "Neurological Rehabilitation", "Cardiopulmonary Physiotherapy",
            "Patient Communication & Motivation", "Evidence-Based Practice",
        ],
        "Biotechnologist": [
            "Molecular Biology & Genetic Engineering", "Cell Culture & Tissue Engineering",
            "Bioinformatics & Computational Tools", "Fermentation Technology",
            "Immunology & Immunotechnology", "Bioprocess Engineering",
            "Bioethics & Biosafety", "Analytical Techniques (HPLC, Mass Spectrometry)",
            "Research Methodology & Scientific Writing", "Statistics & Data Analysis",
        ],
        "Nurse": [
            "Patient Care & Bedside Nursing", "Vital Signs Monitoring & Assessment",
            "Medication Administration & IV Therapy", "Wound Care & Dressing",
            "Infection Control & Sterilization", "Emergency & Critical Care Nursing",
            "Patient Communication & Empathy", "Health Education & Counseling",
            "Documentation & Medical Records", "Teamwork with Doctors & Staff",
        ],
        "Paramedic": [
            "Emergency Medical Response & First Aid", "CPR & Basic Life Support (BLS)",
            "Advanced Cardiac Life Support (ACLS)", "Trauma Assessment & Management",
            "Patient Transport & Ambulance Operations", "Vital Signs Monitoring",
            "Airway Management & Intubation", "Medication Administration (Emergency)",
            "Communication & Teamwork Under Pressure", "Triage & Disaster Management",
        ],

        # ─── CREATIVE / ARTS careers ───
        "Creative Director": [
            "Creative Strategy & Vision", "Brand Development & Identity",
            "Team Leadership & Art Direction", "Design Thinking & Innovation",
            "Adobe Creative Suite (Photoshop, Illustrator, InDesign)", "Typography & Layout",
            "Client Communication & Presentation", "Trend Analysis & Market Awareness",
            "Project Management", "Storytelling & Concept Development",
        ],
        "Lead Designer": [
            "UI/UX Design & Prototyping", "Adobe Creative Suite / Figma / Sketch",
            "Design Systems & Style Guides", "User Research & Usability Testing",
            "Typography, Color Theory & Layout", "Team Mentoring & Design Review",
            "Responsive & Adaptive Design", "Motion Design Basics",
            "Client Communication", "Design Thinking & Problem Solving",
        ],
        "Artist": [
            "Drawing & Sketching (Pencil, Charcoal, Ink)", "Painting (Oil, Acrylic, Watercolor)",
            "Color Theory & Composition", "Sculpture & 3D Art",
            "Art History & Contemporary Art Knowledge", "Digital Art Tools (Procreate, Photoshop)",
            "Portfolio Development", "Creative Expression & Conceptualization",
            "Exhibition & Gallery Management", "Self-Promotion & Art Marketing",
        ],
        "Designer": [
            "Graphic Design (Adobe Suite / Figma)", "UI/UX Design Principles",
            "Typography & Color Theory", "Layout & Composition",
            "Design Thinking & Problem Solving", "Prototyping & Wireframing",
            "Brand Identity Design", "Print & Digital Design",
            "Communication & Presentation", "Portfolio Development",
        ],
        "Content Creator": [
            "Content Writing & Copywriting", "Social Media Management & Strategy",
            "Video Production & Editing (Premiere Pro, Final Cut)", "Photography & Image Editing",
            "SEO & Digital Marketing Basics", "Storytelling & Audience Engagement",
            "Graphic Design Basics (Canva, Photoshop)", "Analytics & Performance Tracking",
            "Blogging & WordPress", "Communication & Personal Branding",
        ],
        "Animator": [
            "2D Animation (Toon Boom, After Effects)", "3D Animation (Maya, Blender, 3ds Max)",
            "Character Design & Rigging", "Storyboarding & Scriptwriting",
            "Motion Graphics & VFX", "Timing, Spacing & Animation Principles",
            "Texturing & Lighting", "Video Editing & Compositing",
            "Drawing & Illustration", "Collaboration & Creative Problem Solving",
        ],
        "Junior Designer": [
            "Adobe Photoshop, Illustrator & InDesign", "Basic UI/UX Principles",
            "Typography & Layout Fundamentals", "Color Theory",
            "Design Briefs & Client Communication", "Digital & Print Design",
            "Attention to Detail", "Time Management",
            "Portfolio Building", "Willingness to Learn & Iterate",
        ],
        "Illustrator": [
            "Digital Illustration (Procreate, Illustrator, Photoshop)", "Traditional Drawing & Sketching",
            "Character & Environment Design", "Color Theory & Composition",
            "Editorial & Book Illustration", "Storyboarding",
            "Typography & Lettering", "Portfolio Development",
            "Client Communication", "Creative Conceptualization",
        ],
        "Crafts Assistant": [
            "Traditional Craft Techniques (Weaving, Pottery, Embroidery)", "Material Knowledge & Selection",
            "Hand Tools & Equipment Usage", "Pattern Making & Design",
            "Quality Inspection", "Color Mixing & Dyeing",
            "Inventory & Supplies Management", "Teamwork & Assisting Senior Craftspeople",
            "Basic Business & Marketing Skills", "Safety Practices",
        ],
        "Graphic Designer": [
            "Adobe Photoshop, Illustrator & InDesign", "Figma / Sketch",
            "Typography & Layout Design", "Color Theory & Branding",
            "Logo & Identity Design", "Web & Social Media Graphics",
            "Print Design (Brochures, Packaging)", "UI Design Basics",
            "Client Communication & Brief Interpretation", "Portfolio Development",
        ],
        "Media": [
            "Media Writing & Journalism Ethics", "Video Production & Editing",
            "Social Media Strategy & Analytics", "Public Relations & Communication",
            "Content Management Systems (CMS)", "Photography Basics",
            "Research & Fact-Checking", "Interview & Reporting Skills",
            "Digital Marketing & SEO", "Audience Analysis & Engagement",
        ],
        "Journalist": [
            "News Writing & Reporting", "Investigative Journalism & Research",
            "Interview Techniques", "Media Law & Ethics",
            "Video / Audio Journalism", "Fact-Checking & Source Verification",
            "Social Media & Digital Journalism", "Data Journalism Basics",
            "Editing & Proofreading", "Public Affairs & Current Events Knowledge",
        ],
        "Filmmaker": [
            "Screenwriting & Storytelling", "Camera Operation & Cinematography",
            "Film Editing (Premiere Pro, DaVinci Resolve, Avid)", "Direction & Shot Composition",
            "Sound Design & Audio Editing", "Lighting Techniques",
            "Production Management & Budgeting", "Acting Direction",
            "Color Grading & Post-Production", "Film History & Theory",
        ],
        "Musician": [
            "Vocal / Instrumental Proficiency", "Music Theory & Composition",
            "Ear Training & Sight Reading", "Music Production (DAW: Logic, Ableton, FL Studio)",
            "Sound Engineering & Mixing", "Performance & Stage Presence",
            "Collaboration & Ensemble Playing", "Music History & Genre Knowledge",
            "Recording Techniques", "Self-Promotion & Music Marketing",
        ],
        "Photographer": [
            "Camera Operation (DSLR / Mirrorless)", "Composition & Framing",
            "Lighting (Natural & Studio)", "Photo Editing (Lightroom, Photoshop)",
            "Portrait, Landscape & Event Photography", "Color Theory & Post-Processing",
            "Client Communication & Brief Handling", "Portfolio Management",
            "Video Basics for Multimedia", "Business & Marketing Skills",
        ],
        "Fashion Designer": [
            "Fashion Illustration & Sketching", "Textile & Fabric Knowledge",
            "Pattern Making & Draping", "Sewing & Garment Construction",
            "Fashion History & Trend Forecasting", "CLO 3D / Adobe Illustrator for Fashion",
            "Color Theory & Fabric Dyeing", "Merchandise & Collection Planning",
            "Fashion Marketing & Branding", "Portfolio Development",
        ],
        "Interior Designer": [
            "Space Planning & Layout Design", "AutoCAD, SketchUp & 3ds Max",
            "Material & Furniture Knowledge", "Color Schemes & Aesthetics",
            "Lighting Design", "Building Codes & Regulations",
            "Client Communication & Presentation", "Project Management & Budgeting",
            "Sustainable & Green Design", "Portfolio Development",
        ],
        "Actor / Performer": [
            "Acting Techniques (Method, Stanislavski, Meisner)", "Voice Modulation & Diction",
            "Body Language & Physical Expression", "Script Analysis & Character Development",
            "Improvisation & Spontaneity", "Dance & Movement Skills",
            "Audition Preparation", "Stage Presence & Confidence",
            "Collaboration with Directors & Cast", "Self-Discipline & Continuous Practice",
        ],

        # ─── FINANCE / BUSINESS careers ───
        "Investment Banker": [
            "Financial Modeling & Valuation", "Mergers & Acquisitions (M&A)",
            "Excel & Financial Tools (Bloomberg Terminal)", "Capital Markets & IPO Process",
            "Pitch Book & Presentation Skills", "Accounting & Financial Statements",
            "Risk Assessment & Due Diligence", "Client Relationship Management",
            "Regulatory Compliance & Ethics", "Communication & Negotiation",
        ],
        "Financial Analyst": [
            "Financial Statement Analysis", "Ratio Analysis & Valuation",
            "Excel (Advanced: Pivot Tables, VBA)", "Financial Modeling & Forecasting",
            "Data Visualization (Tableau, Power BI)", "Market Research & Industry Analysis",
            "Accounting Principles (GAAP / IFRS)", "Risk Management",
            "Communication & Report Writing", "Bloomberg / Reuters Terminal",
        ],
        "Chartered Accountant": [
            "Accounting Standards (Ind AS, IFRS)", "Auditing & Assurance",
            "Taxation (Direct & Indirect – GST)", "Financial Reporting & Analysis",
            "Company Law & Corporate Governance", "Cost & Management Accounting",
            "Advanced Excel & Tally ERP", "Strategic Financial Management",
            "Communication & Client Management", "Ethics & Professional Conduct",
        ],
        "Accountant": [
            "Double-Entry Bookkeeping", "Tally ERP / QuickBooks / SAP",
            "Financial Statements Preparation", "Taxation Basics (GST, TDS, Income Tax)",
            "Bank Reconciliation", "Accounts Payable & Receivable",
            "Excel (Intermediate – Formulas, Charts)", "Audit Support & Documentation",
            "Attention to Detail & Accuracy", "Communication & Reporting",
        ],
        "Business Analyst": [
            "Business Requirements Gathering", "Data Analysis & SQL",
            "Process Mapping & Flowcharting", "Excel & Data Visualization",
            "Stakeholder Communication & Presentation", "Agile & Scrum Methodologies",
            "SWOT / PESTLE Analysis", "Financial Analysis Basics",
            "Documentation & Report Writing", "Problem Solving & Critical Thinking",
        ],
        "Auditor": [
            "Auditing Standards & Techniques", "Internal Controls Assessment",
            "Risk-Based Audit Planning", "Financial Statement Review",
            "Compliance & Regulatory Knowledge", "Sampling & Data Analytics",
            "Excel & Audit Software (CAATs)", "Report Writing & Communication",
            "Attention to Detail & Integrity", "Ethics & Professional Skepticism",
        ],
        "Accounts Assistant": [
            "Basic Bookkeeping & Data Entry", "Tally / QuickBooks Basics",
            "Bank Reconciliation", "Invoice Processing & Filing",
            "Excel (Basic – Formulas, Sorting)", "Attention to Detail",
            "Communication & Teamwork", "Document Management",
            "Basic Taxation Knowledge", "Organizational Skills",
        ],
        "Clerk": [
            "Data Entry & Record Keeping", "MS Office (Word, Excel)",
            "Filing & Document Management", "Communication Skills (Written & Verbal)",
            "Basic Accounting / Ledger Knowledge", "Typing Speed & Accuracy",
            "Customer Service", "Time Management & Organization",
            "Attention to Detail", "Computer Literacy",
        ],
        "Teller": [
            "Cash Handling & Counting", "Banking Software & Systems",
            "Customer Service & Communication", "Transaction Processing",
            "KYC & Compliance Basics", "Attention to Detail & Accuracy",
            "Basic Accounting", "Fraud Detection Awareness",
            "Multitasking & Time Management", "Teamwork",
        ],
        "Business": [
            "Business Strategy & Planning", "Marketing & Sales Management",
            "Financial Literacy & Budgeting", "Leadership & Team Management",
            "Communication & Negotiation", "Operations Management",
            "Market Research & Analysis", "Project Management",
            "Digital Marketing & E-Commerce Basics", "Decision Making & Problem Solving",
        ],
        "Entrepreneur": [
            "Business Plan Development", "Market Research & Validation",
            "Financial Planning & Fundraising", "Leadership & Team Building",
            "Sales & Customer Acquisition", "Digital Marketing & Social Media",
            "Product Development & Innovation", "Risk Assessment & Management",
            "Networking & Pitching", "Resilience & Adaptability",
        ],
        "Economist": [
            "Microeconomics & Macroeconomics", "Econometrics & Statistical Analysis",
            "Data Analysis (Stata, R, Python)", "Economic Policy Analysis",
            "Research Methodology & Academic Writing", "Game Theory & Behavioral Economics",
            "Public Finance & Fiscal Policy", "International Trade & Development Economics",
            "Mathematical Economics", "Communication & Report Writing",
        ],
        "Insurance Professional": [
            "Insurance Products & Policy Knowledge", "Risk Assessment & Underwriting",
            "Claims Processing & Settlement", "Actuarial Science Basics",
            "Regulatory Compliance (IRDA)", "Sales & Client Relationship Management",
            "Financial Planning & Advisory", "Data Analysis & Reporting",
            "Communication & Negotiation", "Customer Service",
        ],
        "Tax Consultant": [
            "Income Tax Act & Direct Taxation", "GST & Indirect Taxation",
            "Tax Planning & Advisory", "Tax Return Filing & Compliance",
            "Transfer Pricing Basics", "Tax Audit & Assessment",
            "Tally / SAP for Tax Accounting", "Corporate Tax & Regulatory Frameworks",
            "Client Communication & Counseling", "Attention to Detail & Accuracy",
        ],
        "Banker": [
            "Banking Products & Services", "Loan Processing & Credit Analysis",
            "Customer Relationship Management", "KYC, AML & Compliance",
            "Financial Statement Reading", "Risk Assessment",
            "Core Banking Software", "Communication & Sales Skills",
            "Regulatory Knowledge (RBI Guidelines)", "Data Analysis & Reporting",
        ],

        # ─── GENERAL / CROSS-DOMAIN careers ───
        "Teacher": [
            "Subject Matter Expertise", "Pedagogy & Teaching Methodology",
            "Classroom Management", "Lesson Planning & Curriculum Design",
            "Communication & Public Speaking", "Student Assessment & Evaluation",
            "Technology in Education (Smart Boards, LMS)", "Patience & Empathy",
            "Inclusive Education & Special Needs Awareness", "Continuous Learning & Professional Development",
        ],
        "Lawyer": [
            "Legal Research & Case Analysis", "Constitutional & Criminal Law",
            "Drafting (Petitions, Contracts, Agreements)", "Argumentation & Advocacy",
            "Client Counseling & Communication", "Court Procedures & Litigation",
            "Corporate & Commercial Law", "Mediation & Negotiation",
            "Legal Writing & Documentation", "Ethics & Professional Conduct",
        ],
        "Civil Servant": [
            "General Knowledge & Current Affairs", "Administrative & Governance Skills",
            "Policy Analysis & Public Administration", "Ethics & Integrity",
            "Decision Making & Leadership", "Communication (Written & Verbal)",
            "Indian Polity, History & Geography", "Economics & Social Issues",
            "Crisis Management", "Interpersonal & Team Skills",
        ],
        "Social Worker": [
            "Community Development & Mobilization", "Counseling & Case Management",
            "Social Research & Needs Assessment", "Empathy & Active Listening",
            "Conflict Resolution & Mediation", "Program Planning & Implementation",
            "Advocacy & Policy Awareness", "Report Writing & Documentation",
            "Cultural Sensitivity & Inclusiveness", "Teamwork & Networking",
        ],
        "Admin": [
            "Office Management & Organization", "MS Office Suite Proficiency",
            "Scheduling & Calendar Management", "Communication (Email, Phone, In-Person)",
            "Data Entry & Record Keeping", "Filing & Document Management",
            "Inventory & Supplies Management", "Basic Accounting & Budgeting",
            "Event Coordination", "Multitasking & Time Management",
        ],
        "Sports Coach": [
            "Sport-Specific Coaching Techniques", "Physical Fitness & Training Programs",
            "Sports Psychology & Motivation", "Nutrition & Injury Prevention",
            "Team Management & Leadership", "Performance Analysis & Video Review",
            "First Aid & Emergency Response", "Communication & Mentoring",
            "Competition Strategy & Tactics", "Athlete Development & Talent Identification",
        ],
        "Chef": [
            "Culinary Techniques & Cooking Methods", "Menu Planning & Recipe Development",
            "Food Safety & Hygiene (HACCP)", "Kitchen Management & Organization",
            "Baking & Pastry Arts", "Flavor Profiling & Plating/Presentation",
            "Inventory & Cost Management", "Team Leadership & Coordination",
            "Time Management & Multitasking", "Creativity & Innovation in Cuisine",
        ],
        "Farmer": [
            "Crop Science & Soil Management", "Irrigation & Water Management",
            "Pesticide & Fertilizer Application", "Farm Equipment Operation & Maintenance",
            "Organic Farming & Sustainable Practices", "Animal Husbandry Basics",
            "Post-Harvest Management & Storage", "Farm Business & Marketing",
            "Weather Monitoring & Crop Planning", "Government Schemes & Subsidies Awareness",
        ],
        "Architect": [
            "Architectural Design & Drafting", "AutoCAD, Revit & SketchUp",
            "Building Materials & Construction Technology", "Structural Fundamentals",
            "Building Codes & Regulations (NBC)", "3D Visualization & Rendering (V-Ray, Lumion)",
            "Sustainable & Green Architecture", "Project Management & Client Communication",
            "Urban Planning & Landscape Design", "Model Making & Portfolio Development",
        ],
    }

    # ── Personalized internships per career ──
    CAREER_INTERNSHIPS = {
        # ─── STEM ───
        "Data Scientist": [
            "Google Data Science Internship", "Microsoft Research Internship",
            "Amazon ML Internship", "Flipkart Data Analyst Internship",
            "IBM Data Science Internship", "TCS Research Internship",
        ],
        "AI Engineer": [
            "Google AI Residency", "Microsoft AI Internship",
            "NVIDIA Deep Learning Internship", "OpenAI Research Internship",
            "Samsung AI Center Internship", "Intel AI Lab Internship",
        ],
        "Engineer": [
            "ISRO Internship Programme", "DRDO Summer Internship",
            "Tata Motors Engineering Internship", "L&T Technical Internship",
            "Siemens Engineering Internship", "Bosch India R&D Internship",
        ],
        "IT Professional": [
            "TCS Digital Internship", "Infosys InStep Internship",
            "Wipro WILP Program", "Cognizant Tech Internship",
            "Accenture Technology Internship", "HCL Tech Internship",
        ],
        "Research Assistant": [
            "IISc Summer Research Fellowship", "IISER Summer Internship",
            "CSIR Research Internship", "TIFR Visiting Student Program",
            "IIT Research Internship (SURGE/SPARK)", "DRDO Internship",
        ],
        "IT Support": [
            "Local IT Company Internship", "Computer Service Center Internship",
            "College IT Department Internship", "Reliance Jio Tech Support Internship",
        ],
        "Lab Technician": [
            "CSIR Lab Internship", "IIT Lab Assistant Internship",
            "Pathology Lab Internship", "State University Lab Internship",
        ],
        "Technical Assistant": [
            "BSNL Technical Internship", "PWD Technical Internship",
            "State Electricity Board Internship", "Local Manufacturing Unit Internship",
        ],

        # ─── MEDICAL ───
        "Doctor": [
            "AIIMS Clinical Internship", "CMC Vellore Hospital Internship",
            "Apollo Hospitals Clinical Rotation", "Fortis Healthcare Internship",
            "Government Hospital Internship", "WHO India Internship",
        ],
        "Surgeon": [
            "AIIMS Surgical Internship", "PGIMER Chandigarh Surgical Rotation",
            "Medanta Hospital Surgical Internship", "CMC Vellore Surgery Department",
            "Army Hospital Surgical Internship",
        ],
        "Medical Researcher": [
            "ICMR Research Internship", "DBT-BINC Fellowship",
            "AIIMS Research Fellowship", "Wellcome Trust India Internship",
            "NCBS Bangalore Research Internship", "CCMB Hyderabad Internship",
        ],
        "Pharmacist": [
            "Cipla Pharma Internship", "Dr. Reddy's Laboratories Internship",
            "Sun Pharma Internship", "NIPER Research Internship",
            "Hospital Pharmacy Internship", "Biocon Internship",
        ],
        "Physiotherapist": [
            "Apollo Physiotherapy Internship", "Max Healthcare Rehab Internship",
            "AIIMS Physiotherapy Clinical Posting", "Sports Authority of India Internship",
            "Fortis Rehab Center Internship",
        ],
        "Biotechnologist": [
            "Biocon Biotech Internship", "DBT-ICT Mumbai Internship",
            "IISc Biotech Lab Internship", "Serum Institute of India Internship",
            "NCBS Bangalore Internship", "Panacea Biotec Internship",
        ],
        "Nurse": [
            "AIIMS Nursing Internship", "Apollo Hospitals Nursing Internship",
            "Government Hospital Nursing Rotation", "Community Health Center Internship",
            "Red Cross India Internship",
        ],
        "Paramedic": [
            "108 Ambulance Service Internship", "Government Hospital Emergency Internship",
            "Red Cross First Aid Internship", "Fire & Emergency Services Internship",
            "Disaster Management Authority Internship",
        ],

        # ─── CREATIVE / ARTS ───
        "Creative Director": [
            "Ogilvy India Creative Internship", "Leo Burnett India Internship",
            "Dentsu Creative Internship", "WPP/GroupM Internship",
            "National Film Development Corporation Internship",
        ],
        "Lead Designer": [
            "Flipkart Design Internship", "Google UX Internship",
            "Razorpay Design Internship", "Swiggy Design Internship",
            "Adobe India Design Internship",
        ],
        "Artist": [
            "National Gallery of Modern Art Internship", "Kochi Biennale Volunteer Program",
            "Art Gallery Internship", "Lalit Kala Akademi Fellowship",
            "Independent Studio Apprenticeship",
        ],
        "Designer": [
            "Design Studio Internship", "Zomato Design Internship",
            "Titan Design Studio Internship", "Tata Elxsi Design Internship",
            "NID Industry Project",
        ],
        "Content Creator": [
            "YouTube Creator Academy Program", "Social Media Agency Internship",
            "Digital Marketing Agency Internship", "Media House Content Internship",
            "Brand Content Internship (Hindustan Unilever/Swiggy)",
        ],
        "Animator": [
            "DreamWorks India Internship", "Green Gold Animation Internship",
            "Technicolor India Internship", "Prime Focus Internship",
            "Reliance Animation Internship",
        ],
        "Junior Designer": [
            "Local Design Studio Internship", "Canva Ambassador Program",
            "Print Shop Design Internship", "Startup Design Internship",
        ],
        "Illustrator": [
            "Children's Book Publisher Internship", "Comic Con Artist Program",
            "Amar Chitra Katha Internship", "Freelance Illustration Apprenticeship",
            "Ad Agency Illustration Internship",
        ],
        "Crafts Assistant": [
            "Handicrafts Board Internship", "Cottage Industry Internship",
            "NIFT Craft Documentation Project", "Artisan Workshop Apprenticeship",
        ],
        "Graphic Designer": [
            "Publicis India Design Internship", "Zomato Brand Design Internship",
            "Times Group Design Internship", "Startup Graphic Design Internship",
            "Print Media Design Internship",
        ],
        "Media": [
            "NDTV Media Internship", "Times of India Internship",
            "India Today Media Internship", "Republic Media Internship",
            "Press Trust of India Internship",
        ],
        "Journalist": [
            "The Hindu Journalism Internship", "Indian Express Internship",
            "Reuters India Internship", "NDTV Editorial Internship",
            "The Wire Fellowship Program",
        ],
        "Filmmaker": [
            "FTII Pune Short Film Project", "Dharma Productions Internship",
            "YRF (Yash Raj Films) Internship", "National Film Archives Internship",
            "Independent Film Production Internship",
        ],
        "Musician": [
            "A.R. Rahman's KM Music Conservatory Program",
            "Berklee India Exchange Program", "Recording Studio Apprenticeship",
            "Music Label Internship (T-Series/Sony Music India)",
            "All India Radio Music Internship",
        ],
        "Photographer": [
            "National Geographic India Internship", "Wedding Photography Apprenticeship",
            "News Agency Photographer Internship", "Ad Agency Photography Internship",
            "Magnum Photos India Fellowship",
        ],
        "Fashion Designer": [
            "NIFT Industry Internship", "Sabyasachi Design Internship",
            "Myntra Fashion Design Internship", "Raymond Design Internship",
            "Lakme Fashion Week Volunteer Program",
        ],
        "Interior Designer": [
            "Godrej Interio Design Internship", "Livspace Design Internship",
            "Architecture Firm Internship", "IKEA India Design Internship",
            "Interior Design Studio Apprenticeship",
        ],
        "Actor / Performer": [
            "National School of Drama Workshop", "FTII Acting Workshop",
            "Theatre Group Apprenticeship", "Film Production House Internship",
            "Barry John Acting Studio Program",
        ],

        # ─── FINANCE ───
        "Investment Banker": [
            "Goldman Sachs India Internship", "JP Morgan India Internship",
            "Morgan Stanley Internship", "ICICI Securities Internship",
            "Kotak Investment Banking Internship", "Deloitte Corporate Finance Internship",
        ],
        "Financial Analyst": [
            "CRISIL Analyst Internship", "ICRA Research Internship",
            "Motilal Oswal Internship", "HDFC Securities Internship",
            "McKinsey India Analyst Internship",
        ],
        "Chartered Accountant": [
            "Big 4 Articleship (Deloitte/PwC/EY/KPMG)", "CA Firm Articleship",
            "Corporate Finance Internship", "Tax Consulting Firm Internship",
            "ICAI Student Programs",
        ],
        "Accountant": [
            "Audit Firm Internship", "CA Office Internship",
            "Corporate Accounts Department Internship", "Bank Back-Office Internship",
        ],
        "Business Analyst": [
            "Deloitte Consulting Internship", "Accenture Strategy Internship",
            "Mu Sigma Analyst Internship", "Flipkart Business Analyst Internship",
            "KPMG Advisory Internship",
        ],
        "Auditor": [
            "Big 4 Audit Internship (Deloitte/PwC/EY/KPMG)", "Grant Thornton Internship",
            "CAG (Comptroller & Auditor General) Internship", "Internal Audit Department Internship",
        ],
        "Accounts Assistant": [
            "Local CA Firm Internship", "Small Business Accounts Internship",
            "Co-operative Bank Internship",
        ],
        "Clerk": [
            "Bank Clerk Training Program", "Government Office Internship",
            "Co-operative Society Internship",
        ],
        "Teller": [
            "SBI Branch Internship", "ICICI Bank Internship",
            "Co-operative Bank Counter Training",
        ],
        "Business": [
            "Startup Incubator Internship (IIM/IIT)", "Entrepreneurship Cell Internship",
            "E-Commerce Startup Internship", "Tata Group Management Internship",
            "Reliance Industries Management Trainee Program",
        ],
        "Entrepreneur": [
            "Startup India Incubator Program", "IIM Entrepreneurship Cell Internship",
            "Y Combinator India Program", "TiE Young Entrepreneurs Program",
            "NASSCOM Startup Warehouse Internship",
        ],
        "Economist": [
            "RBI Research Internship", "NITI Aayog Internship",
            "World Bank India Internship", "NCAER Research Internship",
            "Ministry of Finance Internship",
        ],
        "Insurance Professional": [
            "LIC Internship", "ICICI Prudential Internship",
            "HDFC Life Insurance Internship", "Bajaj Allianz Internship",
        ],
        "Tax Consultant": [
            "Big 4 Tax Internship (Deloitte/PwC/EY/KPMG)", "CA Tax Firm Internship",
            "GST Suvidha Kendra Internship", "Corporate Tax Department Internship",
        ],
        "Banker": [
            "SBI Internship", "RBI Internship",
            "HDFC Bank Internship", "Axis Bank Internship",
            "NABARD Internship",
        ],

        # ─── GENERAL / CROSS-DOMAIN ───
        "Teacher": [
            "Teach For India Fellowship", "School Teaching Internship",
            "NCERT Project Internship", "EdTech Company Internship (BYJU'S/Unacademy)",
            "Private Coaching Institute Internship",
        ],
        "Lawyer": [
            "Law Firm Internship (AZB/Trilegal/Cyril Amarchand)", "District Court Internship",
            "Supreme Court/High Court Internship", "Legal Aid Society Internship",
            "Corporate Legal Department Internship",
        ],
        "Civil Servant": [
            "NITI Aayog Internship", "District Collector Office Internship",
            "Parliament of India Internship", "Ministry Internship Program",
            "Municipal Corporation Internship",
        ],
        "Social Worker": [
            "NGO Internship (CRY/Pratham/Goonj)", "UNICEF India Internship",
            "Government Social Welfare Department Internship",
            "Community Development Center Internship", "Red Cross India Internship",
        ],
        "Admin": [
            "Corporate Administration Internship", "Government Office Internship",
            "University Admin Department Internship", "Hospital Administration Internship",
        ],
        "Sports Coach": [
            "Sports Authority of India Internship", "State Sports Academy Internship",
            "IPL Team Management Internship", "School Sports Coaching Internship",
            "National Sports Federation Internship",
        ],
        "Chef": [
            "Taj Hotels Culinary Internship", "ITC Hotels Kitchen Training",
            "Oberoi Centre of Learning & Development", "Michelin Restaurant Apprenticeship",
            "Cloud Kitchen Startup Internship",
        ],
        "Farmer": [
            "ICAR Agricultural Internship", "Krishi Vigyan Kendra Internship",
            "Organic Farm Internship", "Agricultural University Field Internship",
            "NABARD Rural Internship Program",
        ],
        "Architect": [
            "Architecture Firm Internship (Hafeez Contractor/Morphogenesis)",
            "CPWD (Central Public Works Department) Internship",
            "Urban Planning Authority Internship", "Interior Design Studio Internship",
            "Smart City Project Internship",
        ],
    }

    # ── Career recommendations by category and score tier ──
    if cat_key == "STEM":
        # Question clusters (0-indexed) for STEM:
        # Q1(0)=math/logic  Q2(1)=machines/software  Q3(2)=experiments  Q4(3)=new tech
        # Q5(4)=problem-solving  Q6(5)=coding  Q7(6)=robotics/automation  Q8(7)=science projects
        # Q9(8)=advanced math  Q10(9)=teamwork  Q11(10)=AI/ML  Q12(11)=design/infra
        # Q13(12)=cybersecurity/cloud [NEW]  Q14(13)=biotech/biomed [NEW]
        _a = list(answers) + [3.0] * 14

        _clusters = {
            "ai_ml":       (_a[10] + _a[5]) / 2,                  # Q11(AI/ML) + Q6(coding)
            "architecture":(_a[11] + _a[6]) / 2,                  # Q12(design/infra) + Q7(robotics)
            "coding":      (_a[5]  + _a[1]) / 2,                  # Q6(coding) + Q2(machines/software)
            "engineering": (_a[6]  + _a[3]) / 2,                  # Q7(robotics) + Q4(new tech)
            "science":     (_a[2]  + _a[7]) / 2,                  # Q3(experiments) + Q8(science projects)
            "math":        (_a[0]  + _a[8]) / 2,                  # Q1(math) + Q9(advanced math)
            "cyber":       (_a[12] + _a[5] + _a[3]) / 3,         # Q13(cyber/cloud) + Q6(coding) + Q4(new tech)
            "biotech":     (_a[13] + _a[2] + _a[1]) / 3,         # Q14(biotech/biomed) + Q3(experiments) + Q2(machines)
        }
        _avg_cluster = sum(_clusters.values()) / len(_clusters)
        _max_val = max(_clusters.values())
        _primary = max(_clusters, key=_clusters.get) if _max_val > _avg_cluster + 0.4 else "default"
        # Enthusiast promotion: strong specialty signal overrides low overall score
        _score_tier = score
        if score < 2.5 and _max_val >= 4.5 and _primary != "default":
            _score_tier = 2.5

        if _score_tier >= 4.5:
            if _primary == "ai_ml":
                survey_recommendation = ["AI Engineer", "Data Scientist", "IT Professional"]
                skills = ["Machine Learning", "Deep Learning", "Python/TensorFlow", "Neural Networks"]
            elif _primary == "architecture":
                survey_recommendation = ["Architect", "Engineer", "AI Engineer"]
                skills = ["Systems Design", "CAD/CAM", "Infrastructure Planning", "Robotics"]
            elif _primary == "coding":
                survey_recommendation = ["Data Scientist", "AI Engineer", "IT Professional"]
                skills = ["Machine Learning", "Python/R", "Deep Learning", "Data Engineering"]
            elif _primary == "engineering":
                survey_recommendation = ["Engineer", "AI Engineer", "Architect"]
                skills = ["Robotics", "Systems Engineering", "CAD/CAM", "Automation"]
            elif _primary == "science":
                survey_recommendation = ["Biotechnologist", "Research Assistant", "Data Scientist"]
                skills = ["Bioinformatics", "Lab Research", "Data Analysis", "Scientific Writing"]
            elif _primary == "math":
                survey_recommendation = ["Data Scientist", "Research Assistant", "Engineer"]
                skills = ["Advanced Mathematics", "Statistics", "Algorithm Design"]
            elif _primary == "cyber":
                survey_recommendation = ["IT Professional", "Engineer", "Data Scientist"]
                skills = ["Cybersecurity", "Cloud Computing", "Network Engineering", "Linux/Scripting"]
            elif _primary == "biotech":
                survey_recommendation = ["Biotechnologist", "Research Assistant", "Data Scientist"]
                skills = ["Biotechnology Research", "Bioinformatics", "CRISPR/Gene Editing", "Lab Techniques"]
            else:
                survey_recommendation = ["Data Scientist", "AI Engineer", "Engineer"]
                skills = ["Machine Learning", "Programming", "Mathematics", "Data Analysis"]
            universities = ["IIT Bombay", "IIT Delhi", "IISc Bangalore", "Sathyabama Institute of Science and Technology", "VIT Vellore", "MIT Manipal"]
            internships = ["Google Internship", "Microsoft Internship", "ISRO Internship"]
        elif _score_tier >= 2.5:
            if _primary == "ai_ml":
                survey_recommendation = ["AI Engineer", "IT Professional", "Data Scientist"]
                skills = ["Python Basics", "Intro to ML", "Data Analytics", "Statistics"]
            elif _primary == "architecture":
                survey_recommendation = ["Architect", "Engineer", "Technical Assistant"]
                skills = ["Architecture Design", "CAD Tools", "Structural Systems", "Infrastructure Planning"]
            elif _primary == "coding":
                survey_recommendation = ["IT Professional", "Research Assistant", "Data Scientist"]
                skills = ["Programming", "Database Management", "Web Development"]
            elif _primary == "engineering":
                survey_recommendation = ["Engineer", "Technical Assistant", "IT Professional"]
                skills = ["Engineering Drawing", "Circuit Design", "Technical Problem Solving"]
            elif _primary == "science":
                survey_recommendation = ["Biotechnologist", "Lab Technician", "Research Assistant"]
                skills = ["Lab Techniques", "Biological Research", "Data Recording"]
            elif _primary == "math":
                survey_recommendation = ["Research Assistant", "IT Professional", "Engineer"]
                skills = ["Quantitative Analysis", "Statistics", "Problem Solving"]
            elif _primary == "cyber":
                survey_recommendation = ["IT Professional", "Technical Assistant", "Research Assistant"]
                skills = ["Networking Basics", "Cloud Fundamentals", "Linux", "Security+"]
            elif _primary == "biotech":
                survey_recommendation = ["Biotechnologist", "Lab Technician", "Research Assistant"]
                skills = ["Lab Skills", "Biological Systems", "Data Analysis", "Scientific Writing"]
            else:
                survey_recommendation = ["Engineer", "IT Professional", "Research Assistant"]
                skills = ["Problem Solving", "Programming", "Critical Thinking"]
            universities = ["IIT Madras", "NIT Trichy", "IIIT Hyderabad", "Sathyabama Institute of Science and Technology", "VIT Vellore", "MIT Manipal"]
            internships = ["ISRO Internship", "TCS Internship", "Wipro Internship"]
        else:
            if _primary == "ai_ml":
                survey_recommendation = ["IT Support", "IT Professional", "Technical Assistant"]
                skills = ["Basic Coding", "AI Concepts Intro", "Computer Fundamentals"]
            elif _primary == "architecture":
                survey_recommendation = ["Technical Assistant", "IT Support", "Lab Technician"]
                skills = ["Basic Design", "Tool Handling", "Technical Drawing"]
            elif _primary == "coding":
                survey_recommendation = ["IT Support", "Technical Assistant", "IT Professional"]
                skills = ["Basic Coding", "Troubleshooting", "Computer Fundamentals"]
            elif _primary == "engineering":
                survey_recommendation = ["Technical Assistant", "IT Support", "Lab Technician"]
                skills = ["Basic Electronics", "Tool Handling", "Technical Drawing"]
            elif _primary == "science":
                survey_recommendation = ["Lab Technician", "Technical Assistant", "IT Support"]
                skills = ["Lab Safety", "Basic Biology", "Equipment Handling"]
            elif _primary == "math":
                survey_recommendation = ["Technical Assistant", "IT Support", "Lab Technician"]
                skills = ["Basic Mathematics", "Spreadsheets", "Data Entry"]
            elif _primary == "cyber":
                survey_recommendation = ["IT Support", "Technical Assistant", "IT Professional"]
                skills = ["Basic Networking", "IT Security Fundamentals", "Computer Basics"]
            elif _primary == "biotech":
                survey_recommendation = ["Lab Technician", "Technical Assistant", "IT Support"]
                skills = ["Basic Lab Skills", "Biology Fundamentals", "Equipment Handling"]
            else:
                survey_recommendation = ["IT Support", "Lab Technician", "Technical Assistant"]
                skills = ["Basic Computing", "Troubleshooting", "Teamwork"]
            universities = ["Local Polytechnic", "State Tech Institute", "Sathyabama Institute of Science and Technology", "VIT Vellore", "MIT Manipal"]
            internships = ["Local IT Internship", "Lab Internship"]
    elif cat_key == "CREATIVE":
        # Question clusters (0-indexed) for CREATIVE/ARTS:
        # Q1(0)=visual/musical  Q2(1)=originality  Q3(2)=design/painting/perf  Q4(3)=creative software
        # Q5(4)=presenting      Q6(5)=writing/blogging  Q7(6)=photo/video  Q8(7)=collab
        # Q9(8)=public perf     Q10(9)=new art forms
        # Q11(10)=acting/theatre  Q12(11)=fashion/interior design
        # Q13(12)=dance/choreography [NEW]  Q14(13)=UI/UX/brand design [NEW]
        _a = list(answers) + [3.0] * 14

        _clusters = {
            "acting":        (_a[10] + _a[4] + _a[8]) / 3,   # Q11+Q5+Q9: acting/theatre
            "fashion_design":(_a[11] + _a[0] + _a[2]) / 3,  # Q12+Q1+Q3: fashion/interior
            "music":         (_a[0]  + _a[8]) / 2,           # Q1+Q9: musical expression
            "digital":       (_a[3]  + _a[6]) / 2,           # Q4+Q7: software/photography
            "writing":       (_a[1]  + _a[5]) / 2,           # Q2+Q6: ideas/writing
            "perform":       (_a[4]  + _a[8]) / 2,           # Q5+Q9: presenting/performance
            "visual":        (_a[0]  + _a[2] + _a[9]) / 3,  # Q1+Q3+Q10: art/visual/design
            "collab":        (_a[7]  + _a[1]) / 2,           # Q8+Q2: collaboration
            "dance":         (_a[12] + _a[4] + _a[8]) / 3,  # Q13(dance) + Q5(presenting) + Q9(performance)
            "brand_design":  (_a[13] + _a[3] + _a[9]) / 3,  # Q14(UI/UX/brand) + Q4(creative tools) + Q10(new forms)
        }
        _avg_cluster = sum(_clusters.values()) / len(_clusters)
        _max_val = max(_clusters.values())
        _primary = max(_clusters, key=_clusters.get) if _max_val > _avg_cluster + 0.4 else "default"
        # Enthusiast promotion: strong specialty overrides low overall score
        _score_tier = score
        if score < 2.5 and _max_val >= 4.5 and _primary != "default":
            _score_tier = 2.5

        if _score_tier >= 4.5:
            if _primary == "acting":
                survey_recommendation = ["Actor / Performer", "Filmmaker", "Creative Director"]
                skills = ["Acting Technique", "Script Analysis", "Stage Direction", "Film Production"]
            elif _primary == "fashion_design":
                survey_recommendation = ["Interior Designer", "Fashion Designer", "Lead Designer"]
                skills = ["Spatial Design", "Interior Architecture", "3D Rendering", "Aesthetic Curation"]
            elif _primary == "music":
                survey_recommendation = ["Musician", "Artist", "Actor / Performer"]
                skills = ["Music Theory", "Composition", "Performance", "Studio Recording"]
            elif _primary == "writing":
                survey_recommendation = ["Journalist", "Content Creator", "Creative Director"]
                skills = ["Storytelling", "Writing & Editing", "Research", "Creative Vision"]
            elif _primary == "digital":
                if _a[3] >= _a[6]:  # Q4 (creative software) >= Q7 (photo/video) → animation
                    survey_recommendation = ["Animator", "Photographer", "Graphic Designer"]
                    skills = ["2D/3D Animation", "Motion Graphics", "Adobe Animate", "Blender/Maya"]
                else:  # Q7 > Q4 → photography
                    survey_recommendation = ["Photographer", "Animator", "Graphic Designer"]
                    skills = ["Digital Photography", "Cinematography", "Lightroom/Premiere", "Visual Composition"]
            elif _primary == "perform":
                survey_recommendation = ["Actor / Performer", "Musician", "Artist"]
                skills = ["Performance Art", "Stage Presence", "Musical Theory", "Audience Engagement"]
            elif _primary == "visual":
                survey_recommendation = ["Lead Designer", "Artist", "Creative Director"]
                skills = ["Advanced Visual Design", "Art Direction", "Brand Identity", "Creative Leadership"]
            elif _primary == "collab":
                survey_recommendation = ["Filmmaker", "Creative Director", "Content Creator"]
                skills = ["Film Direction", "Cinematography", "Creative Collaboration", "Multimedia Production"]
            elif _primary == "dance":
                survey_recommendation = ["Actor / Performer", "Musician", "Artist"]
                skills = ["Dance Technique", "Choreography", "Performance Art", "Stage Presence"]
            elif _primary == "brand_design":
                survey_recommendation = ["Lead Designer", "Graphic Designer", "Creative Director"]
                skills = ["UI/UX Design", "Brand Strategy", "Figma/Adobe XD", "Visual Systems"]
            else:
                survey_recommendation = ["Creative Director", "Lead Designer", "Filmmaker"]
                skills = ["Creative Vision", "Leadership", "Advanced Design Tools", "Brand Development"]
            universities = ["NID Ahmedabad", "FTII Pune", "Srishti Manipal Institute", "Sathyabama Institute of Science and Technology", "VIT Vellore", "MIT Manipal"]
            internships = ["Top Studio Internship", "Media House Internship", "Film/Music Industry Internship"]
        elif _score_tier >= 2.5:
            if _primary == "acting":
                survey_recommendation = ["Actor / Performer", "Artist", "Designer"]
                skills = ["Basic Acting", "Voice Training", "Stage Presence", "Creative Storytelling"]
            elif _primary == "fashion_design":
                survey_recommendation = ["Fashion Designer", "Interior Designer", "Designer"]
                skills = ["Textile Basics", "Spatial Awareness", "Fashion Drawing", "Visual Aesthetics"]
            elif _primary == "music":
                survey_recommendation = ["Musician", "Actor / Performer", "Artist"]
                skills = ["Instrument Practice", "Music Appreciation", "Rhythm & Beat", "Performance"]
            elif _primary == "writing":
                survey_recommendation = ["Content Creator", "Journalist", "Designer"]
                skills = ["Content Writing", "Social Media", "SEO", "Storytelling"]
            elif _primary == "digital":
                if _a[3] >= _a[6]:  # creative software ≥ photo/video → animation
                    survey_recommendation = ["Animator", "Graphic Designer", "Photographer"]
                    skills = ["2D/3D Animation", "Motion Graphics", "Digital Art Tools", "After Effects"]
                else:  # photo/video → photography
                    survey_recommendation = ["Photographer", "Graphic Designer", "Animator"]
                    skills = ["Digital Photography", "Adobe Lightroom", "Visual Storytelling", "Composition"]
            elif _primary == "perform":
                survey_recommendation = ["Actor / Performer", "Musician", "Artist"]
                skills = ["Performance Skills", "Voice Training", "Stage Direction"]
            elif _primary == "collab":
                survey_recommendation = ["Filmmaker", "Content Creator", "Designer"]
                skills = ["Film Direction", "Creative Collaboration", "Storytelling", "Project Management"]
            elif _primary == "visual":
                survey_recommendation = ["Artist", "Lead Designer", "Illustrator"]
                skills = ["Fine Arts", "Visual Storytelling", "Digital Illustration", "Portfolio Building"]
            elif _primary == "dance":
                survey_recommendation = ["Actor / Performer", "Artist", "Illustrator"]
                skills = ["Dance Basics", "Physical Performance", "Stage Movement", "Creative Expression"]
            elif _primary == "brand_design":
                survey_recommendation = ["Graphic Designer", "Designer", "Lead Designer"]
                skills = ["Graphic Design", "UI Basics", "Brand Identity", "Adobe Suite"]
            else:
                survey_recommendation = ["Designer", "Content Creator", "Animator"]
                skills = ["Design Tools", "Storytelling", "Visual Thinking"]
            universities = ["Srishti Manipal Institute", "MIT Institute of Design", "NIFT", "Sathyabama Institute of Science and Technology", "VIT Vellore", "MIT Manipal"]
            internships = ["Design Studio Internship", "Art Gallery Internship", "Media Agency Internship"]
        else:
            if _primary == "acting":
                survey_recommendation = ["Actor / Performer", "Musician", "Illustrator"]
                skills = ["Basic Drama", "Expressive Communication", "Creative Confidence"]
            elif _primary == "fashion_design":
                survey_recommendation = ["Fashion Designer", "Junior Designer", "Illustrator"]
                skills = ["Sketching Clothes", "Colour Matching", "Basic Design Fundamentals"]
            elif _primary == "music":
                survey_recommendation = ["Musician", "Illustrator", "Artist"]
                skills = ["Basic Instrument", "Rhythm Practice", "Creative Expression"]
            elif _primary == "writing":
                survey_recommendation = ["Journalist", "Content Creator", "Illustrator"]
                skills = ["Writing Basics", "Research", "Basic Content Creation"]
            elif _primary == "digital":
                survey_recommendation = ["Graphic Designer", "Junior Designer", "Photographer"]
                skills = ["Basic Photoshop", "Digital Tools", "Visual Composition"]
            elif _primary == "perform":
                survey_recommendation = ["Actor / Performer", "Musician", "Illustrator"]
                skills = ["Basic Performance", "Instrument Practice", "Creative Expression"]
            elif _primary == "visual":
                survey_recommendation = ["Crafts Assistant", "Illustrator", "Artist"]
                skills = ["Craft Skills", "Hand-Making", "Basic Drawing", "Colour Fundamentals"]
            elif _primary == "collab":
                survey_recommendation = ["Illustrator", "Crafts Assistant", "Junior Designer"]
                skills = ["Basic Illustration", "Craft Fundamentals", "Creative Expression"]
            elif _primary == "dance":
                survey_recommendation = ["Actor / Performer", "Illustrator", "Crafts Assistant"]
                skills = ["Basic Movement Arts", "Creative Expression", "Physical Storytelling"]
            elif _primary == "brand_design":
                survey_recommendation = ["Junior Designer", "Illustrator", "Graphic Designer"]
                skills = ["Basic Design", "Canva/Figma Basics", "Visual Communication"]
            else:
                survey_recommendation = ["Junior Designer", "Illustrator", "Crafts Assistant"]
                skills = ["Basic Drawing", "Craft Skills", "Colour Theory"]
            universities = ["Local Art College", "State Fine Arts Academy", "Sathyabama Institute of Science and Technology", "VIT Vellore", "MIT Manipal"]
            internships = ["Local Studio Internship", "Community Art Internship"]
    elif cat_key == "FINANCE":
        # Question clusters (0-indexed) for FINANCE:
        # Q1(0)=numbers/budgets  Q2(1)=charts/reports  Q3(2)=markets/banking/economics
        # Q4(3)=investments/savings  Q5(4)=data-driven decisions  Q6(5)=financial news
        # Q7(6)=entrepreneurship/startups  Q8(7)=business competitions  Q9(8)=risk analysis
        # Q10(9)=teamwork in business
        # Q11(10)=financial modelling/equity research  Q12(11)=tax/audit/compliance
        # Q13(12)=retail banking/advisory [NEW]  Q14(13)=economic policy/macroeconomics [NEW]
        _a = list(answers) + [3.0] * 14

        _clusters = {
            "analyst":     (_a[10] + _a[4]) / 2,                  # Q11(valuation/research) + Q5(data-driven)
            "compliance":  (_a[11] + _a[8]) / 2,                  # Q12(tax/audit) + Q9(risk)
            "accounting":  (_a[0]  + _a[1]) / 2,                  # Q1(numbers) + Q2(charts/reports)
            "markets":     (_a[2]  + _a[5]) / 2,                  # Q3(markets/banking) + Q6(financial news)
            "investment":  (_a[3]  + _a[4]) / 2,                  # Q4(savings/investment) + Q5(data-driven)
            "enterprise":  (_a[6]  + _a[7]) / 2,                  # Q7(entrepreneurship) + Q8(business comps)
            "risk":        (_a[8]  + _a[1]) / 2,                  # Q9(risk analysis) + Q2(reports)
            "banking_adv": (_a[12] + _a[2] + _a[5]) / 3,        # Q13(banking/advisory) + Q3(markets) + Q6(news)
            "economics":   (_a[13] + _a[2] + _a[4]) / 3,        # Q14(econ policy) + Q3(markets) + Q5(data)
        }
        _avg_cluster = sum(_clusters.values()) / len(_clusters)
        _max_val = max(_clusters.values())
        _primary = max(_clusters, key=_clusters.get) if _max_val > _avg_cluster + 0.4 else "default"
        _score_tier = score
        if score < 2.5 and _max_val >= 4.5 and _primary != "default":
            _score_tier = 2.5

        if _score_tier >= 4.5:
            if _primary == "analyst":
                survey_recommendation = ["Financial Analyst", "Investment Banker", "Economist"]
                skills = ["Financial Modelling", "Equity Research", "DCF Valuation", "Advanced Excel"]
            elif _primary == "compliance":
                survey_recommendation = ["Tax Consultant", "Chartered Accountant", "Auditor"]
                skills = ["Tax Laws", "IFRS/GAAP Compliance", "Audit Procedures", "Risk Management"]
            elif _primary == "accounting":
                survey_recommendation = ["Chartered Accountant", "Financial Analyst", "Auditor"]
                skills = ["Advanced Accounting", "IFRS/GAAP", "Tax Laws", "Financial Reporting"]
            elif _primary == "markets":
                survey_recommendation = ["Economist", "Investment Banker", "Financial Analyst"]
                skills = ["Macroeconomics", "Economic Modelling", "Bloomberg/Reuters", "Market Analysis"]
            elif _primary == "investment":
                survey_recommendation = ["Financial Analyst", "Investment Banker", "Chartered Accountant"]
                skills = ["Portfolio Management", "DCF Valuation", "Risk Assessment", "Excel Modelling"]
            elif _primary == "enterprise":
                survey_recommendation = ["Entrepreneur", "Business Analyst", "Investment Banker"]
                skills = ["Business Strategy", "Venture Finance", "Pitch Presentation", "Business Modelling"]
            elif _primary == "risk":
                survey_recommendation = ["Investment Banker", "Tax Consultant", "Chartered Accountant"]
                skills = ["Risk Modelling", "Compliance", "Tax Planning", "Actuarial Concepts"]
            elif _primary == "banking_adv":
                survey_recommendation = ["Banker", "Financial Analyst", "Investment Banker"]
                skills = ["Wealth Management", "Financial Advisory", "Banking Products", "Client Relationship Management"]
            elif _primary == "economics":
                survey_recommendation = ["Economist", "Financial Analyst", "Investment Banker"]
                skills = ["Macroeconomics", "Economic Modelling", "Econometrics", "Policy Analysis"]
            else:
                survey_recommendation = ["Investment Banker", "Financial Analyst", "Chartered Accountant"]
                skills = ["Financial Analysis", "Market Research", "Advanced Excel"]
            universities = ["IIM Ahmedabad", "SRCC Delhi", "IIM Bangalore", "Sathyabama Institute of Science and Technology", "VIT Vellore", "MIT Manipal"]
            internships = ["Investment Bank Internship", "Big 4 Accounting Internship", "VC/PE Internship"]
        elif _score_tier >= 2.5:
            if _primary == "analyst":
                survey_recommendation = ["Financial Analyst", "Business Analyst", "Accountant"]
                skills = ["Excel & Power BI", "Financial Modelling Basics", "Investment Research"]
            elif _primary == "compliance":
                survey_recommendation = ["Tax Consultant", "Auditor", "Accountant"]
                skills = ["Tax Filing Basics", "Tally/SAP", "Compliance Documentation"]
            elif _primary == "accounting":
                survey_recommendation = ["Accountant", "Auditor", "Tax Consultant"]
                skills = ["Tally/SAP", "Financial Statements", "Tax Filing", "Bookkeeping"]
            elif _primary == "markets":
                survey_recommendation = ["Banker", "Business Analyst", "Economist"]
                skills = ["Financial Products", "Banking Operations", "Economic Forecasting"]
            elif _primary == "investment":
                survey_recommendation = ["Business Analyst", "Financial Analyst", "Accountant"]
                skills = ["Excel & Power BI", "Investment Research", "Report Writing"]
            elif _primary == "enterprise":
                survey_recommendation = ["Entrepreneur", "Business Analyst", "Banker"]
                skills = ["Business Planning", "Marketing Basics", "Team Leadership"]
            elif _primary == "risk":
                if _a[8] >= _a[1]:  # Q9 (risk analysis) >= Q2 (reports) → insurance/actuarial
                    survey_recommendation = ["Insurance Professional", "Auditor", "Accountant"]
                    skills = ["Risk Assessment", "Insurance Products", "Actuarial Concepts", "MS Excel"]
                else:  # Q2 (reporting) > Q9 → audit-focused
                    survey_recommendation = ["Auditor", "Insurance Professional", "Accountant"]
                    skills = ["Audit Procedures", "Risk Assessment", "Compliance", "MS Excel"]
            elif _primary == "banking_adv":
                survey_recommendation = ["Banker", "Business Analyst", "Accountant"]
                skills = ["Banking Fundamentals", "Financial Products", "Customer Service", "KYC/AML"]
            elif _primary == "economics":
                survey_recommendation = ["Economist", "Business Analyst", "Banker"]
                skills = ["Economic Analysis", "Data Interpretation", "Financial News", "Research Writing"]
            else:
                survey_recommendation = ["Accountant", "Business Analyst", "Auditor"]
                skills = ["Numeracy", "Excel", "Risk Analysis"]
            universities = ["SRCC Delhi", "IIM Indore", "Symbiosis BBA", "Sathyabama Institute of Science and Technology", "VIT Vellore", "MIT Manipal"]
            internships = ["Audit Firm Internship", "Bank Internship", "Insurance Company Internship"]
        else:
            if _primary == "analyst":
                survey_recommendation = ["Accounts Assistant", "Business Analyst", "Clerk"]
                skills = ["Basic Finance", "Spreadsheets", "Organisation Skills"]
            elif _primary == "compliance":
                survey_recommendation = ["Accounts Assistant", "Auditor", "Clerk"]
                skills = ["Basic Risk Awareness", "Attention to Detail", "Documentation"]
            elif _primary == "accounting":
                survey_recommendation = ["Accounts Assistant", "Clerk", "Teller"]
                skills = ["Basic Bookkeeping", "Data Entry", "Attention to Detail"]
            elif _primary == "markets":
                survey_recommendation = ["Teller", "Banker", "Clerk"]
                skills = ["Customer Service", "Banking Basics", "Financial Literacy"]
            elif _primary == "investment":
                survey_recommendation = ["Accounts Assistant", "Clerk", "Teller"]
                skills = ["Basic Finance", "Spreadsheets", "Organisation Skills"]
            elif _primary == "enterprise":
                survey_recommendation = ["Clerk", "Insurance Professional", "Accounts Assistant"]
                skills = ["Basic Business Knowledge", "Communication", "Team Collaboration"]
            elif _primary == "risk":
                survey_recommendation = ["Insurance Professional", "Clerk", "Accounts Assistant"]
                skills = ["Basic Risk Awareness", "Attention to Detail", "Documentation"]
            elif _primary == "banking_adv":
                survey_recommendation = ["Teller", "Banker", "Clerk"]
                skills = ["Banking Basics", "Customer Service", "Cash Handling"]
            elif _primary == "economics":
                survey_recommendation = ["Clerk", "Accounts Assistant", "Teller"]
                skills = ["Basic Economics", "Financial Literacy", "Data Entry"]
            else:
                survey_recommendation = ["Clerk", "Accounts Assistant", "Teller"]
                skills = ["Basic Accounting", "Attention to Detail"]
            universities = ["Local Commerce College", "State Commerce Institute", "Sathyabama Institute of Science and Technology", "VIT Vellore", "MIT Manipal"]
            internships = ["Local Bank Internship", "Accounting Firm Internship"]
    elif cat_key == "MEDICAL":
        # Question clusters (0-indexed) for MEDICAL:
        # Q1(0)=human body/anatomy  Q2(1)=biology/life sciences  Q3(2)=helping sick/injured
        # Q4(3)=chemistry/medicines  Q5(4)=community health service  Q6(5)=diseases/treatments
        # Q7(6)=hospitals/clinical  Q8(7)=patience/empathy  Q9(8)=research/health tech
        # Q10(9)=teamwork in health
        # Q11(10)=surgical/precision medicine interest [NEW]  Q12(11)=emergency/trauma care [NEW]
        # Q13(12)=physiotherapy/sports medicine [NEW]  Q14(13)=mental health/psychology [NEW]
        _a = list(answers) + [3.0] * 14

        _clusters = {
            "surgery":      (_a[10] + _a[0] + _a[6]) / 3,        # Q11+Q1+Q7: surgery/anatomy/clinical
            "emergency":    (_a[11] + _a[2] + _a[4]) / 3,        # Q12+Q3+Q5: emergency/first-aid
            "clinical":     (_a[0]  + _a[6]) / 2,                # Q1+Q7: anatomy/hospital
            "research":     (_a[1]  + _a[8]) / 2,                # Q2+Q9: biology/research
            "pharmacy":     (_a[3]  + _a[1]) / 2,                # Q4+Q2: chemistry/medicines
            "care":         (_a[2]  + _a[7] + _a[4]) / 3,       # Q3+Q8+Q5: helping/empathy/community
            "disease":      (_a[5]  + _a[0]) / 2,                # Q6+Q1: diseases/anatomy
            "physio":       (_a[12] + _a[2] + _a[7]) / 3,       # Q13(physio) + Q3(helping) + Q8(empathy)
            "mental_health":(_a[13] + _a[7] + _a[4]) / 3,       # Q14(mental) + Q8(empathy) + Q5(community)
        }
        _avg_cluster = sum(_clusters.values()) / len(_clusters)
        _max_val = max(_clusters.values())
        _primary = max(_clusters, key=_clusters.get) if _max_val > _avg_cluster + 0.4 else "default"
        _score_tier = score
        if score < 2.5 and _max_val >= 4.5 and _primary != "default":
            _score_tier = 2.5

        if _score_tier >= 4.5:
            if _primary == "surgery":
                survey_recommendation = ["Surgeon", "Doctor", "Medical Researcher"]
                skills = ["Surgical Techniques", "Anatomy & Physiology", "Precision Medicine", "Clinical Diagnosis"]
            elif _primary == "emergency":
                survey_recommendation = ["Doctor", "Paramedic", "Surgeon"]
                skills = ["Emergency Medicine", "Trauma Care", "Triage", "Patient Stabilisation"]
            elif _primary == "clinical":
                survey_recommendation = ["Doctor", "Surgeon", "Medical Researcher"]
                skills = ["Clinical Diagnosis", "Anatomy & Physiology", "Surgical Techniques", "Patient Assessment"]
            elif _primary == "research":
                survey_recommendation = ["Medical Researcher", "Biotechnologist", "Doctor"]
                skills = ["Medical Research", "Bioinformatics", "Lab Research", "Scientific Writing"]
            elif _primary == "pharmacy":
                survey_recommendation = ["Biotechnologist", "Pharmacist", "Medical Researcher"]
                skills = ["Biotechnology Research", "Pharmacology", "Organic Chemistry", "Clinical Trials"]
            elif _primary == "care":
                survey_recommendation = ["Doctor", "Physiotherapist", "Surgeon"]
                skills = ["Patient Care", "Empathy & Communication", "Clinical Assessment", "Healthcare Ethics"]
            elif _primary == "disease":
                survey_recommendation = ["Surgeon", "Doctor", "Medical Researcher"]
                skills = ["Pathology", "Clinical Diagnosis", "Epidemiology", "Treatment Planning"]
            elif _primary == "physio":
                survey_recommendation = ["Physiotherapist", "Doctor", "Paramedic"]
                skills = ["Physiotherapy Techniques", "Musculoskeletal Assessment", "Rehabilitation Exercises", "Sports Medicine"]
            elif _primary == "mental_health":
                survey_recommendation = ["Doctor", "Medical Researcher", "Physiotherapist"]
                skills = ["Psychology", "Psychiatric Assessment", "Cognitive Behavioural Therapy", "Mental Health First Aid"]
            else:
                survey_recommendation = ["Doctor", "Surgeon", "Medical Researcher"]
                skills = ["Clinical Diagnosis", "Anatomy & Physiology", "Medical Research", "Patient Care"]
            universities = ["AIIMS Delhi", "CMC Vellore", "JIPMER Puducherry", "MAMC Delhi", "KEM Mumbai", "AFMC Pune"]
            internships = ["Hospital Clinical Internship", "Medical Research Internship", "Public Health Internship"]
        elif _score_tier >= 2.5:
            if _primary == "surgery":
                survey_recommendation = ["Surgeon", "Doctor", "Physiotherapist"]
                skills = ["Surgical Basics", "Anatomy & Physiology", "Clinical Skills", "Wound Management"]
            elif _primary == "emergency":
                survey_recommendation = ["Paramedic", "Nurse", "Doctor"]
                skills = ["Emergency Response", "First Aid", "CPR/AED", "Trauma Care Basics"]
            elif _primary == "clinical":
                survey_recommendation = ["Physiotherapist", "Pharmacist", "Doctor"]
                skills = ["Rehabilitation Therapy", "Musculoskeletal Assessment", "Patient Interaction"]
            elif _primary == "research":
                survey_recommendation = ["Medical Researcher", "Biotechnologist", "Lab Technician"]
                skills = ["Biomedical Research", "Lab Techniques", "Data Analysis", "Bio-statistics"]
            elif _primary == "pharmacy":
                survey_recommendation = ["Pharmacist", "Biotechnologist", "Lab Technician"]
                skills = ["Pharmaceutical Chemistry", "Dispensing", "Drug Interactions", "Quality Control"]
            elif _primary == "care":
                survey_recommendation = ["Physiotherapist", "Nurse", "Paramedic"]
                skills = ["Patient Communication", "Therapeutic Care", "Community Health", "First Response"]
            elif _primary == "disease":
                survey_recommendation = ["Pharmacist", "Biotechnologist", "Physiotherapist"]
                skills = ["Disease Management", "Pharmacology", "Clinical Research", "Biochemistry"]
            elif _primary == "physio":
                survey_recommendation = ["Physiotherapist", "Nurse", "Paramedic"]
                skills = ["Basic Physiotherapy", "Patient Mobility", "Exercise Therapy", "Anatomy Basics"]
            elif _primary == "mental_health":
                survey_recommendation = ["Doctor", "Nurse", "Physiotherapist"]
                skills = ["Mental Health Awareness", "Patient Counselling", "Empathy Skills", "Psychiatric Support"]
            else:
                survey_recommendation = ["Pharmacist", "Physiotherapist", "Biotechnologist"]
                skills = ["Pharmacology", "Rehabilitation Science", "Biochemistry", "Patient Communication"]
            universities = ["Manipal College of Pharmaceutical Sciences", "NIPER", "CMC Vellore", "BITS Pilani (Pharmacy)", "Jamia Hamdard"]
            internships = ["Pharmacy Internship", "Physiotherapy Clinic Internship", "Biotech Lab Internship"]
        else:
            if _primary == "surgery":
                survey_recommendation = ["Nurse", "Paramedic", "Lab Technician"]
                skills = ["Basic Clinical Skills", "Patient Observation", "Vital Signs Monitoring"]
            elif _primary == "emergency":
                survey_recommendation = ["Paramedic", "Nurse", "Lab Technician"]
                skills = ["First Aid Basics", "Emergency Response", "Patient Handling"]
            elif _primary == "clinical":
                survey_recommendation = ["Nurse", "Paramedic", "Lab Technician"]
                skills = ["Basic Clinical Skills", "Patient Observation", "Vital Signs Monitoring"]
            elif _primary == "research":
                survey_recommendation = ["Lab Technician", "Nurse", "Paramedic"]
                skills = ["Sample Collection", "Basic Lab Procedures", "Data Entry"]
            elif _primary == "pharmacy":
                survey_recommendation = ["Lab Technician", "Pharmacist", "Nurse"]
                skills = ["Lab Safety", "Basic Chemistry", "Equipment Handling"]
            elif _primary == "care":
                survey_recommendation = ["Nurse", "Paramedic", "Lab Technician"]
                skills = ["Basic Patient Care", "First Aid", "Empathy", "Community Health Basics"]
            elif _primary == "disease":
                survey_recommendation = ["Lab Technician", "Nurse", "Paramedic"]
                skills = ["Diagnostic Basics", "Sample Analysis", "Disease Awareness"]
            elif _primary == "physio":
                survey_recommendation = ["Nurse", "Paramedic", "Lab Technician"]
                skills = ["Patient Care", "Basic Movement Assessment", "Empathy & Communication"]
            elif _primary == "mental_health":
                survey_recommendation = ["Nurse", "Paramedic", "Lab Technician"]
                skills = ["Basic Patient Communication", "Empathy", "Mental Health First Aid"]
            else:
                survey_recommendation = ["Nurse", "Lab Technician", "Paramedic"]
                skills = ["Basic Patient Care", "Lab Techniques", "First Aid & Emergency Care", "Teamwork"]
            universities = ["AIIMS Nursing", "RAK College of Nursing", "CMC Vellore Nursing", "State Nursing Colleges"]
            internships = ["Nursing Internship", "Diagnostic Lab Internship", "Community Health Internship"]
    else:
        survey_recommendation = CAREER_LIST[:3] if CAREER_LIST else ["Engineer", "Doctor", "Teacher"]
        skills = ["General Aptitude"]
        universities = ["Sathyabama Institute of Science and Technology"]
        internships = ["General Internship"]

    # ── Collect exams per recommended career ──
    career_exams = {}
    for career in survey_recommendation:
        career_exams[career] = CAREER_EXAMS.get(career, [])

    # ── Collect best colleges per recommended career ──
    career_colleges = {}
    for career in survey_recommendation:
        career_colleges[career] = CAREER_COLLEGES.get(career, universities)

    # ── Collect required skills per recommended career ──
    career_skills = {}
    for career in survey_recommendation:
        career_skills[career] = CAREER_SKILLS.get(career, skills)

    # ── Collect internships per recommended career ──
    career_internships = {}
    for career in survey_recommendation:
        career_internships[career] = CAREER_INTERNSHIPS.get(career, internships)

    grade_recommendation = survey_recommendation

    return {
        "careers": survey_recommendation,
        "skills": skills,
        "career_exams": career_exams,
        "career_colleges": career_colleges,
        "career_skills": career_skills,
        "career_internships": career_internships,
        "universities": universities,
        "internships": internships,
        "survey_recommendation": survey_recommendation,
        "grade_recommendation": grade_recommendation
    }
