"""Complete QA + ML validation system for CareerWave.

Covers:
- Part 1: ML model evaluation (RandomForest vs XGBoost)
- Part 2: Rule-based validation (30+ cases/rule group)
- Part 3: Unified decision engine conflict/stability checks
- Part 4: Pytest execution summary for API/module tests
- Part 5: Edge + stress testing with latency checks
- Part 6: Structured final report generation
"""

from __future__ import annotations

import json
import random
import statistics
import subprocess
import sys
import time
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import StratifiedKFold, cross_val_predict, cross_val_score, train_test_split
from sklearn.preprocessing import LabelEncoder

ROOT = Path(__file__).resolve().parents[2]
API_DIR = ROOT / "CW" / "api"
DATA_DIR = ROOT / "data"
REPORT_PATH = ROOT / "tests" / "qa_system" / "FINAL_TEST_REPORT.md"

sys.path.insert(0, str(API_DIR))

from app import app  # noqa: E402
from services.recommender import generate_recommendations  # noqa: E402
from services.survey_engine import calculate_score  # noqa: E402
from services import unified_decision_engine as ude  # noqa: E402


@dataclass
class ModelMetrics:
    model_name: str
    train_acc: float
    test_acc: float
    cv_acc_mean: float
    cv_acc_std: float
    precision_macro: float
    precision_weighted: float
    recall_macro: float
    recall_weighted: float
    f1_macro: float
    f1_weighted: float
    class_distribution: dict[str, int]
    confusion_matrix: list[list[int]]


@dataclass
class LeakageReport:
    direct_label_derivation_flags: list[str]
    identical_train_test_records: int
    synthetic_too_clean_warning: str


def _load_dataset() -> tuple[pd.DataFrame, pd.Series]:
    rec_path = DATA_DIR / "recommendation_dataset_10000.csv"
    df = pd.read_csv(rec_path)
    df = df.dropna(subset=["category", "q1", "q2", "q3", "q4", "q5", "score", "recommended_career"])

    X = df[["category", "q1", "q2", "q3", "q4", "q5", "score"]].copy()
    y = df["recommended_career"].astype(str)

    le_cat = LabelEncoder()
    X["category"] = le_cat.fit_transform(X["category"].astype(str).str.upper().str.strip())
    return X, y


def _compute_metrics(name: str, model, X_train, X_test, y_train, y_test, y_all) -> ModelMetrics:
    model.fit(X_train, y_train)
    y_pred = model.predict(X_test)

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    cv_scores = cross_val_score(model, pd.concat([X_train, X_test]), pd.concat([y_train, y_test]), cv=cv, scoring="accuracy")

    train_acc = accuracy_score(y_train, model.predict(X_train))
    test_acc = accuracy_score(y_test, y_pred)

    labels_sorted = sorted(set(y_all))
    cm = confusion_matrix(y_test, y_pred, labels=labels_sorted)

    class_dist = pd.Series(y_all).value_counts().sort_index().to_dict()

    return ModelMetrics(
        model_name=name,
        train_acc=float(train_acc),
        test_acc=float(test_acc),
        cv_acc_mean=float(np.mean(cv_scores)),
        cv_acc_std=float(np.std(cv_scores)),
        precision_macro=float(precision_score(y_test, y_pred, average="macro", zero_division=0)),
        precision_weighted=float(precision_score(y_test, y_pred, average="weighted", zero_division=0)),
        recall_macro=float(recall_score(y_test, y_pred, average="macro", zero_division=0)),
        recall_weighted=float(recall_score(y_test, y_pred, average="weighted", zero_division=0)),
        f1_macro=float(f1_score(y_test, y_pred, average="macro", zero_division=0)),
        f1_weighted=float(f1_score(y_test, y_pred, average="weighted", zero_division=0)),
        class_distribution={str(k): int(v) for k, v in class_dist.items()},
        confusion_matrix=cm.tolist(),
    )


def _hash_rows(frame: pd.DataFrame) -> pd.Series:
    """Stable row hash used to enforce no identical rows across splits."""
    return pd.util.hash_pandas_object(frame, index=False)


def _split_without_identical_rows(
    X: pd.DataFrame,
    y: pd.Series,
    test_size: float = 0.2,
    random_state: int = 42,
) -> tuple[np.ndarray, np.ndarray]:
    """Split by unique row hashes so identical feature rows never span train/test."""
    row_hash = _hash_rows(X)
    meta = pd.DataFrame({"idx": np.arange(len(X)), "hash": row_hash, "y": y.astype(str)})

    grouped = meta.groupby("hash", dropna=False)
    hash_labels = grouped["y"].agg(lambda s: s.mode().iat[0] if not s.mode().empty else s.iloc[0])
    unique_hashes = np.array(hash_labels.index)
    unique_labels = np.array(hash_labels.values)

    # Prefer stratification by group label; fallback if class counts are too small.
    try:
        train_hashes, test_hashes = train_test_split(
            unique_hashes,
            test_size=test_size,
            random_state=random_state,
            stratify=unique_labels,
        )
    except ValueError:
        train_hashes, test_hashes = train_test_split(
            unique_hashes,
            test_size=test_size,
            random_state=random_state,
        )

    train_mask = meta["hash"].isin(train_hashes)
    test_mask = meta["hash"].isin(test_hashes)

    train_idx = meta.loc[train_mask, "idx"].to_numpy()
    test_idx = meta.loc[test_mask, "idx"].to_numpy()
    return train_idx, test_idx


def _prepare_clean_split() -> tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series, LabelEncoder]:
    X, y = _load_dataset()
    clean_train_idx, clean_test_idx = _split_without_identical_rows(X, y, test_size=0.2, random_state=42)

    y_encoder = LabelEncoder()
    y_all_encoded = y_encoder.fit_transform(y)

    X_train = X.iloc[clean_train_idx].reset_index(drop=True)
    X_test = X.iloc[clean_test_idx].reset_index(drop=True)
    y_train = pd.Series(y_all_encoded[clean_train_idx])
    y_test = pd.Series(y_all_encoded[clean_test_idx])
    return X_train, X_test, y_train, y_test, y_encoder


def _build_perturbed_variants(row: pd.Series, valid_categories: list[int]) -> list[dict[str, Any]]:
    variants: list[dict[str, Any]] = []
    numeric_cols = ["q1", "q2", "q3", "q4", "q5", "score"]

    for col in numeric_cols:
        for delta in (-1.0, 1.0):
            r = row.copy()
            r[col] = float(r[col]) + delta
            variants.append({"kind": f"{col}_delta_{delta:+.0f}", "row": r})

        for pct in (-0.05, 0.05):
            r = row.copy()
            r[col] = float(r[col]) * (1.0 + pct)
            variants.append({"kind": f"{col}_pct_{pct:+.0%}", "row": r})

    # Slight valid categorical variation using neighboring encoded category value
    cat = int(row["category"])
    if valid_categories:
        sorted_cats = sorted(valid_categories)
        if cat in sorted_cats:
            i = sorted_cats.index(cat)
            if i > 0:
                r = row.copy()
                r["category"] = sorted_cats[i - 1]
                variants.append({"kind": "category_prev_valid", "row": r})
            if i < len(sorted_cats) - 1:
                r = row.copy()
                r["category"] = sorted_cats[i + 1]
                variants.append({"kind": "category_next_valid", "row": r})
    return variants


def _sanitize_frame(frame: pd.DataFrame, numeric_bounds: dict[str, tuple[float, float]], valid_categories: list[int]) -> pd.DataFrame:
    out = frame.copy()
    numeric_cols = ["q1", "q2", "q3", "q4", "q5", "score"]

    for col in numeric_cols:
        out[col] = pd.to_numeric(out[col], errors="coerce")
        lo, hi = numeric_bounds[col]
        med = (lo + hi) / 2.0
        out[col] = out[col].fillna(med).clip(lo - abs(lo) * 0.5 - 5.0, hi + abs(hi) * 0.5 + 5.0)

    out["category"] = pd.to_numeric(out["category"], errors="coerce").fillna(valid_categories[0] if valid_categories else 0)
    if valid_categories:
        min_cat = min(valid_categories)
        max_cat = max(valid_categories)
        out["category"] = out["category"].clip(min_cat, max_cat).round().astype(int)
    else:
        out["category"] = out["category"].round().astype(int)

    return out[["category", "q1", "q2", "q3", "q4", "q5", "score"]]


def _model_feature_importance(model, feature_names: list[str]) -> list[tuple[str, float]]:
    if hasattr(model, "feature_importances_"):
        vals = list(getattr(model, "feature_importances_"))
        ranked = sorted(zip(feature_names, vals), key=lambda x: x[1], reverse=True)
        return [(str(k), float(v)) for k, v in ranked]
    return [(name, 0.0) for name in feature_names]


def run_robustness_testing() -> dict[str, Any]:
    X_train, X_test, y_train, y_test, y_encoder = _prepare_clean_split()
    feature_names = ["category", "q1", "q2", "q3", "q4", "q5", "score"]
    valid_categories = sorted(X_train["category"].astype(int).unique().tolist())
    numeric_cols = ["q1", "q2", "q3", "q4", "q5", "score"]
    numeric_bounds = {c: (float(X_train[c].min()), float(X_train[c].max())) for c in numeric_cols}

    rf = RandomForestClassifier(n_estimators=300, random_state=42, n_jobs=-1)
    rf.fit(X_train, y_train)

    xgb_error = None
    xgb = None
    try:
        from xgboost import XGBClassifier

        xgb = XGBClassifier(
            n_estimators=400,
            max_depth=7,
            learning_rate=0.1,
            subsample=0.8,
            colsample_bytree=0.8,
            random_state=42,
            eval_metric="mlogloss",
        )
        xgb.fit(X_train, y_train)
    except Exception as exc:  # pragma: no cover
        xgb_error = str(exc)

    models: list[tuple[str, Any]] = [("RandomForest", rf)]
    if xgb is not None:
        models.append(("XGBoost", xgb))

    perturbation_stats: dict[str, Any] = {}
    sensitivity_stats: dict[str, Any] = {}
    noise_stats: dict[str, Any] = {}
    consistency_stats: dict[str, Any] = {}
    unstable_scenarios: list[dict[str, Any]] = []

    sample_n = min(120, len(X_test))
    sample_df = X_test.sample(n=sample_n, random_state=42).reset_index(drop=True)

    for model_name, model in models:
        # Part 1: Input perturbation test
        total_variants = 0
        changed_variants = 0
        local_unstable: list[dict[str, Any]] = []

        for i in range(len(sample_df)):
            base = sample_df.iloc[i]
            base_pred = int(model.predict(pd.DataFrame([base]))[0])
            variants = _build_perturbed_variants(base, valid_categories)

            for var in variants:
                total_variants += 1
                row_df = pd.DataFrame([var["row"]])
                row_df = _sanitize_frame(row_df, numeric_bounds, valid_categories)
                pred = int(model.predict(row_df)[0])
                changed = pred != base_pred
                if changed:
                    changed_variants += 1
                    if len(local_unstable) < 10:
                        local_unstable.append(
                            {
                                "model": model_name,
                                "variant": var["kind"],
                                "base_pred": base_pred,
                                "perturbed_pred": pred,
                                "base_input": base.to_dict(),
                                "perturbed_input": row_df.iloc[0].to_dict(),
                            }
                        )

        perturbation_stats[model_name] = {
            "total_perturbations": total_variants,
            "changed_predictions": changed_variants,
            "stable_predictions_pct": float(100.0 * (1.0 - (changed_variants / max(total_variants, 1)))),
            "unstable_predictions_pct": float(100.0 * (changed_variants / max(total_variants, 1))),
        }
        unstable_scenarios.extend(local_unstable)

        # Part 2: Feature sensitivity test
        ranked = _model_feature_importance(model, feature_names)
        top_feats = [name for name, _ in ranked[:3]]
        sensitivity = {}
        sens_sample = sample_df.head(min(80, len(sample_df)))
        for feat in top_feats:
            flips = 0
            total = 0
            for i in range(len(sens_sample)):
                r = sens_sample.iloc[i].copy()
                base_pred = int(model.predict(pd.DataFrame([r]))[0])

                for magnitude in (0.02, 0.05):
                    rr = r.copy()
                    if feat == "category":
                        if len(valid_categories) > 1:
                            rr[feat] = valid_categories[(valid_categories.index(int(rr[feat])) + 1) % len(valid_categories)]
                    else:
                        rr[feat] = float(rr[feat]) * (1.0 + magnitude)

                    rr_df = _sanitize_frame(pd.DataFrame([rr]), numeric_bounds, valid_categories)
                    pred = int(model.predict(rr_df)[0])
                    flips += int(pred != base_pred)
                    total += 1

            sensitivity[feat] = {
                "flip_count": flips,
                "total_trials": total,
                "flip_rate": float(flips / max(total, 1)),
            }

        sensitivity_stats[model_name] = {
            "feature_importance": ranked,
            "top_sensitive_features": sorted(sensitivity.items(), key=lambda x: x[1]["flip_rate"], reverse=True),
        }

        # Part 3: Noise / garbage input test
        garbage_cases = []
        for i in range(90):
            if i % 3 == 0:
                row = {
                    "category": random.choice(valid_categories) if valid_categories else 0,
                    "q1": random.uniform(-1000, 1000),
                    "q2": random.uniform(-1000, 1000),
                    "q3": random.uniform(-1000, 1000),
                    "q4": random.uniform(-1000, 1000),
                    "q5": random.uniform(-1000, 1000),
                    "score": random.uniform(-1000, 1000),
                }
            elif i % 3 == 1:
                row = {
                    "category": random.choice(valid_categories) if valid_categories else 0,
                    "q1": 999999,
                    "q2": -999999,
                    "q3": 1e9,
                    "q4": -1e9,
                    "q5": 0,
                    "score": 1e6,
                }
            else:
                row = {
                    "category": "bad",
                    "q1": "noise",
                    "q2": None,
                    "q3": "12x",
                    "q4": {},
                    "q5": [],
                    "score": "nan",
                }
            garbage_cases.append(row)

        crash_count = 0
        invalid_output_count = 0
        classes = set(int(c) for c in sorted(np.unique(y_train)))
        for row in garbage_cases:
            try:
                df_in = _sanitize_frame(pd.DataFrame([row]), numeric_bounds, valid_categories)
                pred = int(model.predict(df_in)[0])
                if pred not in classes:
                    invalid_output_count += 1
            except Exception:
                crash_count += 1

        noise_stats[model_name] = {
            "total_cases": len(garbage_cases),
            "crashes": crash_count,
            "invalid_class_outputs": invalid_output_count,
            "pass_no_crash": crash_count == 0,
            "pass_valid_output_range": invalid_output_count == 0,
        }

        # Part 4: Consistency test
        cons_sample = sample_df.head(min(20, len(sample_df)))
        per_input = []
        total_consistent = 0
        for i in range(len(cons_sample)):
            row = cons_sample.iloc[i]
            preds = []
            for _ in range(100):
                p = int(model.predict(pd.DataFrame([row]))[0])
                preds.append(p)
            consistent = len(set(preds)) == 1
            total_consistent += int(consistent)
            per_input.append({"index": i, "consistent": consistent, "unique_outputs": sorted(set(preds))})

        consistency_stats[model_name] = {
            "inputs_tested": len(cons_sample),
            "fully_consistent_inputs": total_consistent,
            "consistency_pct": float(100.0 * total_consistent / max(len(cons_sample), 1)),
            "details": per_input[:10],
        }

    # Part 5: Output stability score
    stability_summary = {}
    for model_name in perturbation_stats:
        stable_pct = perturbation_stats[model_name]["stable_predictions_pct"]
        unstable_pct = perturbation_stats[model_name]["unstable_predictions_pct"]
        consistency_pct = consistency_stats.get(model_name, {}).get("consistency_pct", 0.0)
        score = 0.6 * stable_pct + 0.4 * consistency_pct
        stability_summary[model_name] = {
            "stable_predictions_pct": stable_pct,
            "unstable_predictions_pct": unstable_pct,
            "consistency_pct": consistency_pct,
            "output_stability_score": float(score),
        }

    return {
        "models_tested": [m for m, _ in models],
        "xgboost_error": xgb_error,
        "perturbation": perturbation_stats,
        "sensitivity": sensitivity_stats,
        "noise_garbage": noise_stats,
        "consistency": consistency_stats,
        "stability_summary": stability_summary,
        "top_unstable_scenarios": unstable_scenarios[:20],
        "risk_assessment": {
            "is_reliable_under_small_changes": all(v["output_stability_score"] >= 90.0 for v in stability_summary.values()),
            "note": "Lower stability score indicates prediction flips under small perturbations and higher operational risk.",
        },
    }


def run_rule_breaking_audit() -> dict[str, Any]:
    """Aggressively probe rule-based logic for conflicts, undefined behavior, and weak fallbacks."""
    from unittest.mock import patch

    findings_conflicts: list[dict[str, Any]] = []
    findings_undefined: list[dict[str, Any]] = []
    findings_weak_fallback: list[dict[str, Any]] = []
    findings_coverage_gaps: list[dict[str, Any]] = []
    findings_redundancy: list[dict[str, Any]] = []

    # PART 1: RULE CONFLICT TESTING
    border_scores = [2.49, 2.5, 2.51, 4.49, 4.5, 4.51]
    ambiguous_categories = ["ARTS", "CREATIVE", "creative", "STEM", "stem", "INVALID"]
    conflict_cases = []
    for category in ambiguous_categories:
        for score in border_scores:
            conflict_cases.append(
                {
                    "category": category,
                    "score_data": {
                        "score": score,
                        "answers": [5, 5, 5, 1, 1, 1, 1, 1, 1, 1],
                    },
                }
            )

    # Multiple rules simultaneously true in unified decision path.
    overlapping_scenarios = [
        {
            "name": "rule_ml_disagree_low_conf",
            "payload": {"category": "STEM", "answers": [3] * 10},
            "ml": ("Media", 0.50),
            "rule_top": "Engineer",
        },
        {
            "name": "rule_ml_disagree_high_conf",
            "payload": {"category": "STEM", "answers": [3] * 10},
            "ml": ("Data Scientist", 0.90),
            "rule_top": "Engineer",
        },
        {
            "name": "category_guardrail_overlap",
            "payload": {"category": "STEM", "answers": [5] * 10},
            "ml": ("Media", 0.99),
            "rule_top": "Engineer",
        },
    ]

    overlap_results = []
    for sc in overlapping_scenarios:
        with patch.object(ude, "predict_role_with_confidence", return_value=sc["ml"]), patch.object(
            ude,
            "generate_recommendations",
            return_value={"careers": [sc["rule_top"]], "career_skills": {sc["rule_top"]: ["SkillA"]}},
        ):
            out1 = ude.get_final_recommendation(sc["payload"])
            out2 = ude.get_final_recommendation(sc["payload"])

        consistent_priority = out1.get("source") == out2.get("source") and out1.get("career") == out2.get("career")
        overlap_results.append(
            {
                "scenario": sc["name"],
                "applied_rule_source": out1.get("source"),
                "career": out1.get("career"),
                "priority_consistent": consistent_priority,
            }
        )
        if not consistent_priority:
            findings_conflicts.append(overlap_results[-1])

    # PART 2: EDGE CASE RULE TESTING
    edge_cases = [
        {"category": None, "score_data": {}},
        {"category": "", "score_data": {"answers": [3] * 10}},
        {"category": "STEM", "score_data": {"score": None, "answers": None}},
        {"category": "UNEXPECTED", "score_data": {"score": 3.0, "answers": [3] * 10}},
        {"category": "CREATIVE", "score_data": {"score": "NaN", "answers": ["x"] * 10}},
    ]

    edge_results = []
    for case in edge_cases:
        try:
            out = generate_recommendations(case["category"] or "", case["score_data"])
            safe = isinstance(out, dict) and isinstance(out.get("careers"), list) and len(out.get("careers", [])) > 0
            edge_results.append({"input": case, "safe": safe, "output_sample": str(out)[:220]})
            if not safe:
                findings_undefined.append(edge_results[-1])
        except Exception as exc:
            edge_results.append({"input": case, "safe": False, "error": str(exc)})
            findings_undefined.append(edge_results[-1])

    # PART 3: CONTRADICTION DETECTION
    # Similar inputs with tiny score deltas should not oscillate irrationally.
    contradiction_pairs = []
    for c in ["STEM", "CREATIVE", "FINANCE", "MEDICAL"]:
        a = generate_recommendations(c, {"score": 2.49, "answers": [3] * 10})
        b = generate_recommendations(c, {"score": 2.50, "answers": [3] * 10})
        c_out = generate_recommendations(c, {"score": 2.51, "answers": [3] * 10})

        top_a = (a.get("careers") or [""])[0]
        top_b = (b.get("careers") or [""])[0]
        top_c = (c_out.get("careers") or [""])[0]

        abrupt = len({top_a, top_b, top_c}) >= 3
        contradiction_pairs.append(
            {
                "category": c,
                "tops": [top_a, top_b, top_c],
                "abrupt_switch": abrupt,
            }
        )
        if abrupt:
            findings_conflicts.append(contradiction_pairs[-1])

    # Redundant-rule heuristic: distinct category+tier returning identical top list repeatedly.
    seen = {}
    for c in ["STEM", "CREATIVE", "FINANCE", "MEDICAL"]:
        for s in [1.5, 3.0, 4.8]:
            out = generate_recommendations(c, {"score": s, "answers": [3] * 10})
            tops = tuple((out.get("careers") or [])[:3])
            key = tops
            if key in seen and seen[key] != (c, s):
                findings_redundancy.append({"first": seen[key], "second": (c, s), "top3": list(tops)})
            else:
                seen[key] = (c, s)

    # PART 4: FALLBACK VALIDATION
    fallback_cases = [
        ude.get_fallback_recommendation("Invalid category provided.", category="INVALID"),
        ude.get_fallback_recommendation("Missing category", category=None),
    ]

    # Force low-confidence ML path and ensure fallback/priority behavior remains meaningful.
    with patch.object(ude, "predict_role_with_confidence", return_value=("Unknown", 0.01)), patch.object(
        ude,
        "generate_recommendations",
        return_value={"careers": ["Career Exploration"], "career_skills": {"Career Exploration": ["Communication"]}},
    ):
        low_conf_out = ude.get_final_recommendation({"category": "INVALID", "answers": [0] * 10})

    fallback_cases.append(low_conf_out)

    for fb in fallback_cases:
        weak = (
            not isinstance(fb, dict)
            or not str(fb.get("career", "")).strip()
            or fb.get("career") == "Career Exploration"
            and "reasoning" in fb
            and len(str(fb.get("reasoning", ""))) < 15
        )
        if weak:
            findings_weak_fallback.append({"fallback_output": fb})

    # PART 5: RULE COVERAGE GAP
    # Generate clearly out-of-distribution inputs and inspect safety.
    gap_inputs = [
        {"category": "", "score": -999, "answers": []},
        {"category": "???", "score": 999, "answers": [999] * 50},
        {"category": "\\n", "score": None, "answers": [None, "bad", {}]},
        {"category": "CREATIVE", "score": float("nan"), "answers": [float("nan")] * 10},
    ]

    coverage_results = []
    for gi in gap_inputs:
        try:
            out = generate_recommendations(gi["category"], {"score": gi["score"], "answers": gi["answers"]})
            safe = isinstance(out, dict) and len(out.get("careers", [])) > 0
            coverage_results.append({"input": gi, "safe": safe, "output_sample": str(out)[:220]})
            if not safe:
                findings_coverage_gaps.append(coverage_results[-1])
        except Exception as exc:
            coverage_results.append({"input": gi, "safe": False, "error": str(exc)})
            findings_coverage_gaps.append(coverage_results[-1])

    critical_failures = []
    for bucket_name, bucket in [
        ("conflicts", findings_conflicts),
        ("undefined", findings_undefined),
        ("fallback", findings_weak_fallback),
        ("coverage", findings_coverage_gaps),
    ]:
        if bucket:
            critical_failures.append({"type": bucket_name, "count": len(bucket)})

    return {
        "conflict_rule_scenarios": overlap_results,
        "edge_case_results": edge_results,
        "contradiction_results": contradiction_pairs,
        "redundant_rule_signals": findings_redundancy[:20],
        "fallback_checks": fallback_cases,
        "coverage_gap_results": coverage_results,
        "findings": {
            "conflicting_rule_scenarios": findings_conflicts[:20],
            "undefined_behavior_cases": findings_undefined[:20],
            "weak_fallback_logic": findings_weak_fallback[:20],
            "rule_coverage_gaps": findings_coverage_gaps[:20],
            "critical_failures": critical_failures,
        },
    }


def run_system_consistency_audit() -> dict[str, Any]:
    """System-level consistency checks across recommendation, fit, counselor, and CWI modules."""
    client = app.test_client()

    # Auth for protected routes
    signup = client.post(
        "/api/auth/signup",
        json={"email": f"sysqa_{int(time.time())}@example.com", "password": "QaStrong!123", "full_name": "System QA"},
    )
    token = signup.get_json().get("token") if signup.is_json else None
    headers = {"Authorization": f"Bearer {token}"} if token else {}

    def _domain(career: str, category: str | None = None) -> str:
        name = (career or "").lower()
        if any(k in name for k in ["doctor", "nurse", "pharma", "medical", "surgeon", "physio"]):
            return "MEDICAL"
        if any(k in name for k in ["designer", "media", "artist", "animator", "fashion", "journal"]):
            return "CREATIVE"
        if any(k in name for k in ["account", "bank", "finance", "analyst", "invest", "ca/cfa", "business"]):
            return "FINANCE"
        if any(k in name for k in ["engineer", "software", "data", "ai", "it", "robotics"]):
            return "STEM"
        return (category or "UNKNOWN").upper()

    inconsistent_scenarios: list[dict[str, Any]] = []
    module_disagreements: list[dict[str, Any]] = []
    pipeline_instability: list[dict[str, Any]] = []
    ux_contradictions: list[dict[str, Any]] = []
    history_drift: list[dict[str, Any]] = []

    base_inputs = [
        {"category": "STEM", "answers": [5, 5, 5, 4, 4, 3, 3, 2, 2, 2]},
        {"category": "CREATIVE", "answers": [2, 4, 5, 5, 5, 4, 4, 3, 3, 2]},
        {"category": "FINANCE", "answers": [4, 5, 4, 5, 4, 3, 3, 2, 2, 2]},
        {"category": "MEDICAL", "answers": [4, 5, 4, 4, 4, 3, 3, 3, 2, 2]},
    ]

    # PART 1: CROSS-MODULE CONSISTENCY
    cross_rows = []
    for payload in base_inputs:
        rec_resp = client.post("/recommend", json=payload, headers=headers)
        rec_json = rec_resp.get_json(silent=True) or {}
        rec_career = ((rec_json.get("recommendation") or {}).get("career")
                      or ((rec_json.get("recommendations") or {}).get("careers") or [""])[0])

        fit_payload = {
            "marks": 85,
            "subject_preference": "science",
            "learning_speed": "fast",
            "technical_skills": {"programming": 7},
            "soft_skills": {"communication": 7},
            "interests": ["technology"],
            "logical_score": 8,
            "creative_score": 6,
            "analytical_score": 8,
            "answers": payload["answers"],
            "category": payload["category"],
        }
        fit_resp = client.post(f"/fit-score/report/{rec_career or 'Engineer'}", json=fit_payload)
        fit_json = fit_resp.get_json(silent=True) or {}
        fit_career = ((fit_json.get("recommendation") or {}).get("career")
                      or (fit_json.get("career") or ""))

        counselor_resp = client.post(
            "/counselor/chat",
            json={
                "message": f"Can you guide me for {rec_career or payload['category']}?",
                "context": {
                    "career": rec_career,
                    "category": payload["category"],
                    "answers": payload["answers"],
                },
            },
            headers=headers,
        )
        counselor_json = counselor_resp.get_json(silent=True) or {}
        counselor_career = ((counselor_json.get("recommendation") or {}).get("career") or "")

        cwi_resp = client.post(
            "/api/cwi",
            json={
                "career": rec_career or payload["category"],
                "interest": 80,
                "skill": 75,
                "academics": 82,
                "personality": 70,
                "demand": 88,
            },
        )
        cwi_json = cwi_resp.get_json(silent=True) or {}
        cwi_career = cwi_json.get("career", "")

        domains = {
            "recommend": _domain(rec_career, payload["category"]),
            "fit": _domain(fit_career, payload["category"]),
            "counselor": _domain(counselor_career, payload["category"]),
            "cwi": _domain(cwi_career, payload["category"]),
        }
        agreed = len(set(domains.values())) == 1

        row = {
            "input": payload,
            "careers": {
                "recommend": rec_career,
                "fit": fit_career,
                "counselor": counselor_career,
                "cwi": cwi_career,
            },
            "domains": domains,
            "agreed": agreed,
        }
        cross_rows.append(row)
        if not agreed:
            module_disagreements.append(row)
            inconsistent_scenarios.append({"type": "cross_module", "detail": row})

    # PART 2: PIPELINE CONSISTENCY
    for payload in base_inputs:
        base_bundle = ude.get_recommendation_bundle(payload)
        perturbed = {"category": payload["category"], "answers": payload["answers"][:]}
        perturbed["answers"][0] = min(5, max(1, perturbed["answers"][0] + 1))
        perturbed_bundle = ude.get_recommendation_bundle(perturbed)

        same_decision = (
            (base_bundle.get("recommendation") or {}).get("career")
            == (perturbed_bundle.get("recommendation") or {}).get("career")
        )
        ml_flip = ((base_bundle.get("ml") or {}).get("career") != (perturbed_bundle.get("ml") or {}).get("career"))
        rule_flip = ((base_bundle.get("rule_recommendations") or {}).get("careers", [""])[0]
                     != (perturbed_bundle.get("rule_recommendations") or {}).get("careers", [""])[0])

        if (ml_flip != rule_flip) and (not same_decision):
            row = {
                "input": payload,
                "perturbed": perturbed,
                "base_final": (base_bundle.get("recommendation") or {}).get("career"),
                "perturbed_final": (perturbed_bundle.get("recommendation") or {}).get("career"),
                "ml_flip": ml_flip,
                "rule_flip": rule_flip,
            }
            pipeline_instability.append(row)
            inconsistent_scenarios.append({"type": "pipeline", "detail": row})

    # PART 3: USER EXPERIENCE CONSISTENCY
    for payload in base_inputs[:2]:
        rec_resp = client.post("/recommend", json=payload, headers=headers)
        rec_json = rec_resp.get_json(silent=True) or {}
        rec_career = ((rec_json.get("recommendation") or {}).get("career")
                      or ((rec_json.get("recommendations") or {}).get("careers") or [""])[0])

        qa = client.post(
            "/counselor/chat",
            json={"message": f"How can I become {rec_career}?", "context": {"career": rec_career, "answers": payload["answers"]}},
            headers=headers,
        )
        qa_json = qa.get_json(silent=True) or {}
        reply = (qa_json.get("reply") or "")

        fit = client.post(
            f"/fit-score/report/{rec_career or 'Engineer'}",
            json={"answers": payload["answers"], "category": payload["category"], "marks": 80},
        )
        fit_json = fit.get_json(silent=True) or {}
        fit_rec = ((fit_json.get("recommendation") or {}).get("career") or "")

        insights = client.get(f"/career/insights/{rec_career or 'Engineer'}")
        insights_json = insights.get_json(silent=True) or {}
        insight_blob = json.dumps(insights_json)[:600].lower()

        contradiction = False
        if rec_career and fit_rec and _domain(rec_career, payload["category"]) != _domain(fit_rec, payload["category"]):
            contradiction = True
        if rec_career and reply and rec_career.lower() not in reply.lower() and len(reply) > 40:
            contradiction = True
        if rec_career and insight_blob and rec_career.lower() not in insight_blob and "error" not in insight_blob:
            contradiction = True

        if contradiction:
            row = {
                "input": payload,
                "recommended": rec_career,
                "fit_recommended": fit_rec,
                "chat_excerpt": reply[:220],
                "insight_excerpt": insight_blob[:220],
            }
            ux_contradictions.append(row)
            inconsistent_scenarios.append({"type": "ux", "detail": row})

    # PART 4: MEMORY / HISTORY CONSISTENCY
    memory_payload = {"category": "STEM", "answers": [4, 4, 4, 4, 4, 3, 3, 3, 3, 3]}
    q = "I want to become a data scientist. What should I do next?"
    c1 = client.post("/counselor/chat", json={"message": q, "context": memory_payload}, headers=headers)
    c2 = client.post("/counselor/chat", json={"message": q, "context": memory_payload}, headers=headers)
    j1 = c1.get_json(silent=True) or {}
    j2 = c2.get_json(silent=True) or {}
    r1 = ((j1.get("recommendation") or {}).get("career") or "")
    r2 = ((j2.get("recommendation") or {}).get("career") or "")
    if r1 != r2:
        row = {"query": q, "first": r1, "second": r2}
        history_drift.append(row)
        inconsistent_scenarios.append({"type": "memory", "detail": row})

    return {
        "cross_module_rows": cross_rows,
        "inconsistent_scenarios": inconsistent_scenarios,
        "module_disagreements": module_disagreements,
        "pipeline_instability_cases": pipeline_instability,
        "ux_contradictions": ux_contradictions,
        "memory_history_drift": history_drift,
        "critical_system_flaws": [
            {
                "type": t,
                "count": len(v),
            }
            for t, v in [
                ("module_disagreements", module_disagreements),
                ("pipeline_instability", pipeline_instability),
                ("ux_contradictions", ux_contradictions),
                ("memory_drift", history_drift),
            ]
            if v
        ],
    }


def _detect_data_leakage(X_train, X_test, y: pd.Series, metrics: list[ModelMetrics]) -> LeakageReport:
    flags: list[str] = []

    # Heuristic: suspicious feature names and near-perfect deterministic mapping
    suspicious_tokens = ["label", "target", "career"]
    for col in X_train.columns:
        lower = str(col).lower()
        if any(tok in lower for tok in suspicious_tokens) and lower not in ("category",):
            flags.append(f"Potential direct label-derived feature name: {col}")

    # Record overlap
    train_records = set(map(tuple, X_train.to_numpy().tolist()))
    test_records = set(map(tuple, X_test.to_numpy().tolist()))
    overlap = len(train_records.intersection(test_records))

    # Synthetic too clean warning
    best_cv = max(m.cv_acc_mean for m in metrics)
    missing_ratio = float(X_train.isna().sum().sum() + X_test.isna().sum().sum()) / float((len(X_train) + len(X_test)) * X_train.shape[1])
    unique_ratio = float(len(set(map(tuple, pd.concat([X_train, X_test]).to_numpy().tolist()))) / (len(X_train) + len(X_test)))
    synthetic_warning = ""
    if best_cv > 0.98 and missing_ratio < 0.001 and unique_ratio > 0.95:
        synthetic_warning = (
            "WARNING: Metrics are very high on a very clean dataset; likely synthetic or low-noise distribution. "
            "Real-world reliability may be significantly lower."
        )

    return LeakageReport(
        direct_label_derivation_flags=flags,
        identical_train_test_records=overlap,
        synthetic_too_clean_warning=synthetic_warning,
    )


def run_ml_evaluation() -> dict[str, Any]:
    X, y = _load_dataset()
    idx = np.arange(len(X))
    old_train_idx, old_test_idx = train_test_split(idx, test_size=0.2, random_state=42, stratify=y)
    clean_train_idx, clean_test_idx = _split_without_identical_rows(X, y, test_size=0.2, random_state=42)

    old_X_train = X.iloc[old_train_idx]
    old_X_test = X.iloc[old_test_idx]
    old_y_train = y.iloc[old_train_idx]
    old_y_test = y.iloc[old_test_idx]

    clean_X_train = X.iloc[clean_train_idx]
    clean_X_test = X.iloc[clean_test_idx]
    clean_y_train = y.iloc[clean_train_idx]
    clean_y_test = y.iloc[clean_test_idx]

    rf_old = RandomForestClassifier(n_estimators=300, random_state=42, n_jobs=-1)
    rf_new = RandomForestClassifier(n_estimators=300, random_state=42, n_jobs=-1)

    old_metrics: list[ModelMetrics] = [
        _compute_metrics("RandomForest", rf_old, old_X_train, old_X_test, old_y_train, old_y_test, y)
    ]
    metrics: list[ModelMetrics] = [
        _compute_metrics("RandomForest", rf_new, clean_X_train, clean_X_test, clean_y_train, clean_y_test, y)
    ]

    xgb_error_old = None
    xgb_error = None
    try:
        from xgboost import XGBClassifier

        y_encoded = LabelEncoder().fit_transform(y)
        old_y_xgb_train = pd.Series(y_encoded[old_train_idx])
        old_y_xgb_test = pd.Series(y_encoded[old_test_idx])
        clean_y_xgb_train = pd.Series(y_encoded[clean_train_idx])
        clean_y_xgb_test = pd.Series(y_encoded[clean_test_idx])

        xgb_old = XGBClassifier(
            n_estimators=400,
            max_depth=7,
            learning_rate=0.1,
            subsample=0.8,
            colsample_bytree=0.8,
            random_state=42,
            eval_metric="mlogloss",
        )
        xgb_new = XGBClassifier(
            n_estimators=400,
            max_depth=7,
            learning_rate=0.1,
            subsample=0.8,
            colsample_bytree=0.8,
            random_state=42,
            eval_metric="mlogloss",
        )
        old_metrics.append(
            _compute_metrics("XGBoost", xgb_old, old_X_train, old_X_test, old_y_xgb_train, old_y_xgb_test, pd.Series(y_encoded))
        )
        metrics.append(
            _compute_metrics("XGBoost", xgb_new, clean_X_train, clean_X_test, clean_y_xgb_train, clean_y_xgb_test, pd.Series(y_encoded))
        )
    except Exception as exc:  # pragma: no cover
        xgb_error_old = str(exc)
        xgb_error = str(exc)

    leakage = _detect_data_leakage(clean_X_train, clean_X_test, y, metrics)

    best = sorted(metrics, key=lambda m: (m.f1_weighted, m.cv_acc_mean), reverse=True)[0]
    overfit_gap = {m.model_name: (m.train_acc - m.test_acc) for m in metrics}

    old_by_name = {m.model_name: m for m in old_metrics}
    new_by_name = {m.model_name: m for m in metrics}
    model_names = sorted(set(old_by_name.keys()).intersection(new_by_name.keys()))
    accuracy_comparison = {
        name: {
            "old_accuracy": float(old_by_name[name].test_acc),
            "new_accuracy": float(new_by_name[name].test_acc),
            "delta": float(new_by_name[name].test_acc - old_by_name[name].test_acc),
        }
        for name in model_names
    }

    old_overlap = len(set(_hash_rows(old_X_train).tolist()).intersection(set(_hash_rows(old_X_test).tolist())))
    clean_overlap = len(set(_hash_rows(clean_X_train).tolist()).intersection(set(_hash_rows(clean_X_test).tolist())))

    return {
        "metrics": [asdict(m) for m in metrics],
        "old_metrics": [asdict(m) for m in old_metrics],
        "leakage": asdict(leakage),
        "old_identical_train_test_records": old_overlap,
        "cleaned_identical_train_test_records": clean_overlap,
        "accuracy_comparison": accuracy_comparison,
        "best_model": best.model_name,
        "best_model_justification": (
            f"Selected {best.model_name} because it has highest weighted F1 ({best.f1_weighted:.4f}) "
            f"with CV accuracy {best.cv_acc_mean:.4f}."
        ),
        "overfit_gaps": overfit_gap,
        "xgboost_error": xgb_error,
        "xgboost_error_old": xgb_error_old,
    }


def run_rule_validation() -> dict[str, Any]:
    categories = ["STEM", "CREATIVE", "FINANCE", "MEDICAL", "ARTS", "INVALID"]
    scores = [0, 1, 2.49, 2.5, 3, 4.49, 4.5, 5, None]
    answer_shapes = [
        [1] * 10,
        [3] * 10,
        [5] * 10,
        [1, 2, 3],
        ["x"] * 10,
        [],
        None,
    ]

    cases = []
    for c in categories:
        for s in scores:
            for a in answer_shapes:
                cases.append((c, {"score": s, "answers": a}))

    rows = []
    conflicts = []
    missing_coverage = []

    for category, score_data in cases:
        expected = "Non-empty careers list and defined keys"
        try:
            actual = generate_recommendations(category, score_data)
            passed = (
                isinstance(actual, dict)
                and isinstance(actual.get("careers"), list)
                and len(actual.get("careers", [])) > 0
                and all(k in actual for k in ("skills", "career_exams", "career_colleges", "career_skills", "career_internships"))
            )
        except Exception as exc:
            actual = {"error": str(exc)}
            passed = False

        row = {
            "input": {"category": category, "score_data": score_data},
            "expected": expected,
            "actual": actual if passed else str(actual)[:500],
            "pass": passed,
        }
        rows.append(row)

        if not passed:
            conflicts.append(row)

    # Missing coverage heuristics
    if not any((c[0] or "").upper() == "INVALID" for c in cases):
        missing_coverage.append("No invalid-category cases generated")
    if not any(c[1]["answers"] is None for c in cases):
        missing_coverage.append("No null-answer cases generated")

    return {
        "total_cases": len(rows),
        "passed": sum(1 for r in rows if r["pass"]),
        "failed": sum(1 for r in rows if not r["pass"]),
        "rule_conflicts": conflicts[:20],
        "missing_coverage": missing_coverage,
        "sample_rows": rows[:20],
    }


def run_unified_decision_validation() -> dict[str, Any]:
    from unittest.mock import patch

    scenarios = [
        {"name": "conflict_low_conf", "ml": ("Media", 0.50), "rule": "Engineer", "category": "STEM"},
        {"name": "conflict_high_conf", "ml": ("Data Scientist", 0.90), "rule": "Engineer", "category": "STEM"},
        {"name": "threshold_049", "ml": ("Engineer", 0.49), "rule": "Data Scientist", "category": "STEM"},
        {"name": "threshold_050", "ml": ("Engineer", 0.50), "rule": "Data Scientist", "category": "STEM"},
        {"name": "threshold_051", "ml": ("Engineer", 0.51), "rule": "Data Scientist", "category": "STEM"},
        {"name": "category_mismatch", "ml": ("Media", 0.95), "rule": "Engineer", "category": "STEM"},
    ]

    results = []
    inconsistent = []

    for sc in scenarios:
        with patch.object(ude, "predict_role_with_confidence", return_value=sc["ml"]), patch.object(
            ude,
            "generate_recommendations",
            return_value={"careers": [sc["rule"]], "career_skills": {sc["rule"]: ["SkillA"]}},
        ):
            out1 = ude.get_final_recommendation({"category": sc["category"], "answers": [3] * 10})
            out2 = ude.get_final_recommendation({"category": sc["category"], "answers": [3] * 10})

        stable = out1 == out2
        if not stable:
            inconsistent.append({"scenario": sc["name"], "out1": out1, "out2": out2})

        results.append({"scenario": sc["name"], "result": out1, "stable": stable})

    return {
        "total_scenarios": len(results),
        "inconsistent_outputs": inconsistent,
        "results": results,
    }


def run_edge_stress() -> dict[str, Any]:
    random.seed(42)
    client = app.test_client()

    # Create auth token once
    signup = client.post(
        "/api/auth/signup",
        json={"email": f"stress_{int(time.time())}@example.com", "password": "QaStrong!123", "full_name": "Stress"},
    )
    token = signup.get_json().get("token") if signup.is_json else None
    headers = {"Authorization": f"Bearer {token}"} if token else {}

    cases = []
    categories = ["STEM", "CREATIVE", "FINANCE", "MEDICAL", "INVALID", "", None]
    for i in range(50):
        if i % 10 == 0:
            answers = []
        elif i % 10 == 1:
            answers = [random.randint(-100, 100) for _ in range(10)]
        elif i % 10 == 2:
            answers = [random.random() * 1000 for _ in range(10)]
        elif i % 10 == 3:
            answers = ["noise"] * 10
        elif i % 10 == 4:
            answers = [5] * 1000
        else:
            answers = [random.randint(1, 5) for _ in range(10)]

        payload = {"category": random.choice(categories), "answers": answers}

        t0 = time.perf_counter()
        resp = client.post("/recommend", json=payload, headers=headers)
        latency = time.perf_counter() - t0

        cases.append(
            {
                "payload": payload,
                "status": resp.status_code,
                "latency_sec": latency,
                "ok": resp.status_code in (200, 400, 401),
                "under_2s": latency < 2.0,
            }
        )

    crashes = [c for c in cases if c["status"] >= 500]
    slow = [c for c in cases if not c["under_2s"]]

    return {
        "total_cases": len(cases),
        "non_crash_cases": len(cases) - len(crashes),
        "crash_cases": len(crashes),
        "slow_cases_over_2s": len(slow),
        "median_latency_sec": statistics.median([c["latency_sec"] for c in cases]),
        "max_latency_sec": max(c["latency_sec"] for c in cases),
        "sample_cases": cases[:15],
    }


def run_pytest_suite() -> dict[str, Any]:
    cmd = [sys.executable, "-m", "pytest", "-q", "tests/qa_system/test_api_and_modules.py", "tests/qa_system/test_unified_engine_rules.py"]
    proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)
    return {
        "exit_code": proc.returncode,
        "stdout_tail": "\n".join(proc.stdout.splitlines()[-40:]),
        "stderr_tail": "\n".join(proc.stderr.splitlines()[-40:]),
    }


def _metrics_table(metrics: list[dict[str, Any]]) -> str:
    header = "| Model | Accuracy(test) | Precision macro/weighted | Recall macro/weighted | F1 macro/weighted | CV Acc (mean+-std) | Train-Test Gap |"
    sep = "|---|---:|---:|---:|---:|---:|---:|"
    rows = []
    for m in metrics:
        gap = m["train_acc"] - m["test_acc"]
        rows.append(
            "| {model} | {acc:.4f} | {pm:.4f}/{pw:.4f} | {rm:.4f}/{rw:.4f} | {f1m:.4f}/{f1w:.4f} | {cv:.4f}+-{std:.4f} | {gap:.4f} |".format(
                model=m["model_name"],
                acc=m["test_acc"],
                pm=m["precision_macro"],
                pw=m["precision_weighted"],
                rm=m["recall_macro"],
                rw=m["recall_weighted"],
                f1m=m["f1_macro"],
                f1w=m["f1_weighted"],
                cv=m["cv_acc_mean"],
                std=m["cv_acc_std"],
                gap=gap,
            )
        )
    return "\n".join([header, sep, *rows])


def generate_report(results: dict[str, Any]) -> str:
    ml = results["ml"]
    rule = results["rule"]
    ude_res = results["unified"]
    api = results["pytest"]
    edge = results["edge"]
    robust = results["robustness"]
    rule_break = results["rule_breaking"]
    system_consistency = results["system_consistency"]

    critical = []
    if ml["leakage"]["identical_train_test_records"] > 0:
        critical.append("Identical train/test records detected -> leakage risk.")
    if rule["failed"] > 0:
        critical.append(f"Rule validation failed for {rule['failed']} cases.")
    if ude_res["inconsistent_outputs"]:
        critical.append("Unified decision engine showed inconsistent outputs in repeated same-input runs.")
    if api["exit_code"] != 0:
        critical.append("Pytest suite has failing tests.")
    if edge["crash_cases"] > 0:
        critical.append("Edge/stress produced server-side crashes (5xx).")

    if not critical:
        critical.append("No P0 blockers in this run, but robustness risks remain.")

    conclusion = (
        "This system can fail in real-world noisy traffic if trained primarily on synthetic-clean data. "
        "Most likely first breakpoints: distribution drift in recommendation inputs, category mismatch conflicts, "
        "and LLM route degradation when external dependency quality drops."
    )

    report = f"""# Complete Testing System Report

## 1. ML Metrics Table
{_metrics_table(ml['metrics'])}

## 2. Model Comparison (RandomForest vs XGBoost)
- Best model: **{ml['best_model']}**
- Justification: {ml['best_model_justification']}
- Accuracy comparison (old split vs cleaned no-overlap split): `{json.dumps(ml['accuracy_comparison'])}`
- Overfitting gaps: `{json.dumps(ml['overfit_gaps'])}`
- Data leakage checks:
  - Direct label-derived feature flags: `{ml['leakage']['direct_label_derivation_flags']}`
    - Identical records in old split train/test: **{ml['old_identical_train_test_records']}**
    - Identical records in cleaned split train/test: **{ml['cleaned_identical_train_test_records']}**
  - Synthetic cleanliness warning: {ml['leakage']['synthetic_too_clean_warning'] or 'None'}
- XGBoost load status: `{ml['xgboost_error'] or 'OK'}`

## 3. Rule-Based Validation Summary
- Total cases: **{rule['total_cases']}**
- Passed: **{rule['passed']}**
- Failed: **{rule['failed']}**
- Missing coverage notes: `{rule['missing_coverage']}`
- Sample Input/Expected/Actual/PassFail rows included in JSON artifact.

## 4. Decision Engine Stability Analysis
- Total conflict/threshold scenarios: **{ude_res['total_scenarios']}**
- Inconsistent outputs: **{len(ude_res['inconsistent_outputs'])}**
- Stability requirement met: **{len(ude_res['inconsistent_outputs']) == 0}**

## 5. API + Module Test Summary
- Pytest exit code: **{api['exit_code']}**
- Test output tail:

```text
{api['stdout_tail']}
```

## 6. Edge Case Results
- Total stress cases: **{edge['total_cases']}**
- Crash cases (5xx): **{edge['crash_cases']}**
- Slow cases (>2s): **{edge['slow_cases_over_2s']}**
- Median latency (s): **{edge['median_latency_sec']:.4f}**
- Max latency (s): **{edge['max_latency_sec']:.4f}**

## 7. CRITICAL ISSUES FOUND
"""

    for item in critical:
        report += f"- {item}\n"

    report += f"""

## 8. Robustness Summary (Adversarial + Consistency)
- Models tested: `{robust['models_tested']}`
- Stability summary: `{json.dumps(robust['stability_summary'])}`
- Top unstable scenarios captured: **{len(robust['top_unstable_scenarios'])}**
- Most sensitive features (per model):
"""

    for model_name, details in robust["sensitivity"].items():
        top3 = details.get("top_sensitive_features", [])[:3]
        report += f"- {model_name}: `{top3}`\n"

    report += f"""
- Noise/garbage handling:
  - `{json.dumps(robust['noise_garbage'])}`
- Risk assessment:
  - Reliable under small changes: **{robust['risk_assessment']['is_reliable_under_small_changes']}**
  - Note: {robust['risk_assessment']['note']}

## 9. Rule-Breaking Audit (Aggressive)
- Conflicting rule scenarios: `{json.dumps(rule_break['findings']['conflicting_rule_scenarios'])}`
- Undefined behavior cases: `{json.dumps(rule_break['findings']['undefined_behavior_cases'])}`
- Weak fallback logic: `{json.dumps(rule_break['findings']['weak_fallback_logic'])}`
- Rule coverage gaps: `{json.dumps(rule_break['findings']['rule_coverage_gaps'])}`
- Critical failures: `{json.dumps(rule_break['findings']['critical_failures'])}`

## 10. System-Level Consistency Audit
- Inconsistent scenarios: `{json.dumps(system_consistency['inconsistent_scenarios'])}`
- Module disagreements: `{json.dumps(system_consistency['module_disagreements'])}`
- Pipeline instability cases: `{json.dumps(system_consistency['pipeline_instability_cases'])}`
- User experience contradictions: `{json.dumps(system_consistency['ux_contradictions'])}`
- Critical system-level flaws: `{json.dumps(system_consistency['critical_system_flaws'])}`

## 11. HONEST CONCLUSION
{conclusion}

## 12. Recommendations
- Improve data quality:
  - Add real-world, noisy, and temporally recent samples; include missing values and contradictory signals.
  - Track drift by category and retrain with production-like distributions.
- Improve model robustness:
  - Calibrate confidence, add adversarial validation, and enforce strict schema checks before inference.
  - Use threshold tuning based on business-cost curves, not only aggregate accuracy.
- Fix rule conflicts:
  - Convert rule branches into a tested decision table and add explicit precedence contracts.
  - Add invariant tests for category-guardrails and fallback consistency.
"""
    return report


def main() -> int:
    results = {
        "ml": run_ml_evaluation(),
        "rule": run_rule_validation(),
        "unified": run_unified_decision_validation(),
        "pytest": run_pytest_suite(),
        "edge": run_edge_stress(),
        "robustness": run_robustness_testing(),
        "rule_breaking": run_rule_breaking_audit(),
        "system_consistency": run_system_consistency_audit(),
    }

    report = generate_report(results)
    REPORT_PATH.write_text(report, encoding="utf-8")

    json_path = REPORT_PATH.with_suffix(".json")
    json_path.write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")

    print(f"Report written: {REPORT_PATH}")
    print(f"Raw results written: {json_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
