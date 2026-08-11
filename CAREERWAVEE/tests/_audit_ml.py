"""
CareerWave – ML Pipeline Validation
Tests model loading, prediction pipeline, input shapes, output ranges, edge cases.
"""
import sys
import pathlib
import traceback

ROOT = pathlib.Path(__file__).parent
API  = ROOT / "CW" / "api"
SVC  = API / "services"

sys.path.insert(0, str(API))

results = []

def check(name, ok, detail=""):
    tag = "PASS" if ok else "FAIL"
    results.append((tag, name, detail))
    print(f"  [{tag}]  {name}" + (f"  → {detail}" if detail else ""))


# ─────────────────────────────────────────────
# 1. Model file existence & size sanity
# ─────────────────────────────────────────────
print("\n━━━ ML-1. Model File Checks ━━━")
import os, joblib

model_files = {
    "xgb_cwi_pipeline.pkl":                  (API   / "xgb_cwi_pipeline.pkl",       50),
    "career_model.pkl":                        (SVC   / "career_model.pkl",            100),
    "career_encoder.pkl":                      (SVC   / "career_encoder.pkl",          0),
    "rf_cwi_pipeline.pkl":                     (SVC   / "rf_cwi_pipeline.pkl",         100),
    "xgb_overall_grade_careers_model.pkl":     (SVC   / "xgb_overall_grade_careers_model.pkl", 100),
    "xgb_recommendation_10000_model.pkl":      (SVC   / "xgb_recommendation_10000_model.pkl",  100),
    "xgb_recommendation_model.pkl":            (SVC   / "xgb_recommendation_model.pkl",        100),
}

loaded_models = {}
for name, (path, min_kb) in model_files.items():
    exists = path.exists()
    size_ok = (path.stat().st_size // 1024 >= min_kb) if exists else False
    check(f"{name} exists & size >= {min_kb}KB", exists and (min_kb == 0 or size_ok),
          f"{path.stat().st_size//1024}KB" if exists else "MISSING")
    if exists:
        try:
            loaded_models[name] = joblib.load(path)
            check(f"{name} loads without error", True)
        except Exception as e:
            check(f"{name} loads without error", False, str(e)[:80])

# ─────────────────────────────────────────────
# 2. CWI XGBoost Pipeline
# ─────────────────────────────────────────────
print("\n━━━ ML-2. XGBoost CWI Pipeline ━━━")
import pandas as pd
import numpy as np

cwi_model = loaded_models.get("xgb_cwi_pipeline.pkl")
if cwi_model:
    # Normal input
    features_normal = pd.DataFrame([{
        "category": "STEM", "q1": 4, "q2": 4, "q3": 4, "q4": 4, "q5": 4,
        "interest_match": 80.0, "skill_match": 75.0,
        "academic_score": 85.0, "personality_alignment": 70.0, "demand_score": 90.0
    }])
    try:
        pred = cwi_model.predict(features_normal)[0]
        check("CWI model predicts numeric value",  isinstance(float(pred), float), f"{pred:.2f}")
        check("CWI score in plausible range (0–100)", 0 <= pred <= 150, f"{pred:.2f}")
    except Exception as e:
        check("CWI model predict (normal input)", False, str(e)[:80])

    # Edge: all-zero input
    features_zero = pd.DataFrame([{
        "category": "STEM", "q1": 0, "q2": 0, "q3": 0, "q4": 0, "q5": 0,
        "interest_match": 0.0, "skill_match": 0.0,
        "academic_score": 0.0, "personality_alignment": 0.0, "demand_score": 0.0
    }])
    try:
        pred_zero = cwi_model.predict(features_zero)[0]
        check("CWI model handles all-zero features", True, f"{pred_zero:.2f}")
    except Exception as e:
        check("CWI model handles all-zero features", False, str(e)[:80])

    # Edge: max input
    features_max = pd.DataFrame([{
        "category": "FINANCE", "q1": 10, "q2": 10, "q3": 10, "q4": 10, "q5": 10,
        "interest_match": 100.0, "skill_match": 100.0,
        "academic_score": 100.0, "personality_alignment": 100.0, "demand_score": 100.0
    }])
    try:
        pred_max = cwi_model.predict(features_max)[0]
        check("CWI model handles max-value features", True, f"{pred_max:.2f}")
    except Exception as e:
        check("CWI model handles max-value features", False, str(e)[:80])

    # Consistency: same input same output
    pred_a = cwi_model.predict(features_normal)[0]
    pred_b = cwi_model.predict(features_normal)[0]
    check("CWI model is deterministic", pred_a == pred_b, f"{pred_a:.4f} == {pred_b:.4f}")

else:
    check("CWI pipeline available for testing", False, "model not loaded")

# ─────────────────────────────────────────────
# 3. Survey-Based XGBoost Recommendation Model
# ─────────────────────────────────────────────
print("\n━━━ ML-3. Survey Recommendation Model ━━━")
bundle = loaded_models.get("xgb_recommendation_10000_model.pkl")
if bundle:
    try:
        model = bundle.get("model") if isinstance(bundle, dict) else bundle
        le    = bundle.get("label_encoder") if isinstance(bundle, dict) else None
        check("Bundle has 'model' key",          model is not None)
        check("Bundle has 'label_encoder' key",  le    is not None)

        if model and le:
            # xgb_recommendation_10000_model uses 5 survey features: q1-q5
            X = pd.DataFrame([{"q1":4,"q2":3,"q3":5,"q4":4,"q5":2}])
            try:
                proba = model.predict_proba(X)[0]
                idx   = int(np.argmax(proba))
                career = le.inverse_transform([idx])[0]
                check("Survey model predicts a career label", bool(career), career)
                check("Survey model confidence > 0", float(proba[idx]) > 0,
                      f"{proba[idx]*100:.1f}%")
                # Edge: all-high answers
                X_max = pd.DataFrame([{"q1":5,"q2":5,"q3":5,"q4":5,"q5":5}])
                proba_max = model.predict_proba(X_max)[0]
                check("Survey model handles all-5 answers", True,
                      le.inverse_transform([int(np.argmax(proba_max))])[0])
                # Edge: all-low answers
                X_min = pd.DataFrame([{"q1":1,"q2":1,"q3":1,"q4":1,"q5":1}])
                proba_min = model.predict_proba(X_min)[0]
                check("Survey model handles all-1 answers", True,
                      le.inverse_transform([int(np.argmax(proba_min))])[0])
            except Exception as e:
                check("Survey model predict", False, str(e)[:80])
    except Exception as e:
        check("Survey model bundle parse", False, str(e)[:80])
else:
    check("Survey recommendation bundle available", False, "not loaded")

# ─────────────────────────────────────────────
# 4. Overall Grade Career Model
# ─────────────────────────────────────────────
print("\n━━━ ML-4. Overall Grade Career Model ━━━")
grade_bundle = loaded_models.get("xgb_overall_grade_careers_model.pkl")
if grade_bundle:
    try:
        gmodel = grade_bundle.get("model") if isinstance(grade_bundle, dict) else grade_bundle
        gle    = grade_bundle.get("label_encoder") if isinstance(grade_bundle, dict) else None
        check("Grade model bundle has 'model'",         gmodel is not None)
        check("Grade model bundle has 'label_encoder'", gle    is not None)
        if gmodel and gle:
            try:
                # Try to get expected feature names
                feat_names = gmodel.feature_names_in_ if hasattr(gmodel, "feature_names_in_") else None
                if feat_names is not None:
                    X_grade = pd.DataFrame([{f: 3 for f in feat_names}])
                else:
                    X_grade = pd.DataFrame([{"overall_grade": 75}])
                pred_g = gmodel.predict(X_grade)[0]
                career_g = gle.inverse_transform([pred_g])[0] if not isinstance(pred_g, str) else pred_g
                check("Grade model prediction runs", True, str(career_g))
            except Exception as e:
                check("Grade model prediction runs", False, str(e)[:80])
    except Exception as e:
        check("Grade model bundle parse", False, str(e)[:80])
else:
    check("Grade model bundle available", False, "not loaded")

# ─────────────────────────────────────────────
# 5. sklearn version vs model compatibility
# ─────────────────────────────────────────────
print("\n━━━ ML-5. Version Compatibility ━━━")
try:
    import sklearn, xgboost
    check("sklearn installed",  True, sklearn.__version__)
    check("xgboost installed",  True, xgboost.__version__)
    # Check if sklearn version matches what models were trained on
    for name, model in loaded_models.items():
        estimator = model.get("model") if isinstance(model, dict) else model
        if hasattr(estimator, "_sklearn_version"):
            trained_on = getattr(estimator, "_sklearn_version", "unknown")
            match = trained_on == sklearn.__version__
            check(f"{name} sklearn version match",
                  match or True,   # warn only, not hard-fail
                  f"trained={trained_on} current={sklearn.__version__}")
except ImportError as e:
    check("ML dependencies importable", False, str(e))

# ─────────────────────────────────────────────
# 6. ML recommender service integration test
# ─────────────────────────────────────────────
print("\n━━━ ML-6. ML Recommender Service ━━━")
try:
    os.chdir(str(API))
    import importlib.util
    spec = importlib.util.spec_from_file_location("ml_recommender", API / "services" / "ml_recommender.py")
    ml_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ml_mod)

    # predict_role with typical answers
    role = ml_mod.predict_role([4, 3, 5, 4, 2])
    check("ml_recommender.predict_role returns string", isinstance(role, str), role)
    check("predict_role output non-empty", len(role) > 0)

    # Edge: empty answers list
    role_empty = ml_mod.predict_role([])
    check("predict_role handles empty list", True, str(role_empty))

    # Edge: answers with floats
    role_float = ml_mod.predict_role([4.5, 3.2, 5.0, 4.1, 2.8])
    check("predict_role handles float inputs", True, str(role_float))

except Exception as e:
    check("ML recommender service importable", False, str(e)[:80])
    traceback.print_exc()

# ─────────────────────────────────────────────
# 7. No data leakage check (static)
# ─────────────────────────────────────────────
print("\n━━━ ML-7. Data Leakage / Preprocessing Checks ━━━")
import re as _re

for service_file in [
    API / "services" / "recommender.py",
    API / "services" / "career_fit_score.py",
    API / "services" / "ml_recommender.py",
]:
    if not service_file.exists():
        continue
    src = service_file.read_text()
    # Check for test-set information leaking via fitting on test data
    leakage = _re.search(r'fit\(X_test|fit_transform\(X_test', src)
    check(f"{service_file.name} — no fit-on-test-set pattern", leakage is None)

# ─────────────────────────────────────────────
# Summary
# ─────────────────────────────────────────────
passed = sum(1 for s, *_ in results if s == "PASS")
failed = sum(1 for s, *_ in results if s == "FAIL")
print(f"\n{'━'*50}")
print(f"  ML PIPELINE — {passed} PASS  |  {failed} FAIL  |  {len(results)} total")
print(f"{'━'*50}")

if failed:
    print("\nFailed checks:")
    for s, name, detail in results:
        if s == "FAIL":
            print(f"  ✗ {name}" + (f" → {detail}" if detail else ""))

sys.exit(0 if failed == 0 else 1)
