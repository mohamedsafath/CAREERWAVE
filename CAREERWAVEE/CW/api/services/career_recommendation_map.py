def load_career_recommendations():
    import logging
    import pandas as pd
    _logger = logging.getLogger(__name__)
    recommendations = {}
    try:
        import os
        dataset_path = os.path.join(os.path.dirname(__file__), 'master_dataset_filled.csv')
        df = pd.read_csv(dataset_path, usecols=[
            'cmeta_career_name', 'skills', 'ug_course', 'ug_specialization', 'certificate_title', 'cmeta_skill_cluster'
        ])
        grouped = df.groupby('cmeta_career_name')
        for career, group in grouped:
            skills = set()
            exams = set()
            universities = set()
            internships = set()
            # Collect skills
            for val in group['skills'].dropna():
                skills.update([s.strip() for s in str(val).split(',') if s.strip()])
            # Collect courses and specializations as universities
            for val in group['ug_course'].dropna():
                universities.add(str(val).strip())
            for val in group['ug_specialization'].dropna():
                universities.add(str(val).strip())
            # Collect certificate titles as exams
            for val in group['certificate_title'].dropna():
                exams.add(str(val).strip())
            # Use skill cluster as internships (for demo)
            for val in group['cmeta_skill_cluster'].dropna():
                internships.add(str(val).strip())
            recommendations[career] = {
                "careers": [career],
                "exams": list(exams),
                "skills": list(skills),
                "universities": list(universities),
                "internships": list(internships)
            }
    except Exception as e:
        _logger.error("Could not enrich recommendations: %s", e)
        recommendations["Generalist"] = {
            "careers": ["Generalist"],
            "exams": [],
            "skills": [],
            "universities": [],
            "internships": []
        }
    return recommendations
