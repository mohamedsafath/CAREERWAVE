#!/usr/bin/env python3
"""Reproducible 4-model training, held-out evaluation, robustness, and resource benchmark."""

from __future__ import annotations

import json
import os
import platform
import resource
import sys
import time
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import sklearn
import xgboost

REPO_ROOT = Path(__file__).resolve().parents[1]
API_DIR = REPO_ROOT / "CAREERWAVEE" / "CW" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from ml.data_preparation import load_and_prepare_dataset
from ml.evaluation import evaluate_classifier, evaluate_regressor
from ml.feature_schema import FEATURE_COLUMNS, OPTIONAL_NUMERIC_FEATURES, TARGET_COLUMN
from ml.registry import register_experimental_model
from ml.splitting import leakage_resistant_split, save_split_manifest
from ml.training import save_experimental_artifact, train_candidate_model
from services.recommender import generate_recommendations
from services.survey_engine import calculate_score


def _rss_mb() -> float:
    usage = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    # macOS reports bytes, Linux reports kilobytes
    if sys.platform == "darwin":
        return round(usage / (1024 * 1024), 2)
    return round(usage / 1024, 2)


def run_benchmark(dataset_path: Path, version_tag: str = "survey-v1", seed: int = 42) -> dict[str, Any]:
    df_prep, prep_report = load_and_prepare_dataset(dataset_path)
    df_train, df_val, df_test, split_meta = leakage_resistant_split(
        df_prep,
        test_size=0.15,
        val_size=0.15,
        seed=seed,
    )

    eval_dir = REPO_ROOT / "artifacts" / "evaluation"
    artifacts_dir = REPO_ROOT / "artifacts" / "experimental"
    manifest_path = save_split_manifest(
        split_meta,
        dataset_sha256=prep_report["source_sha256"],
        manifest_path=eval_dir / f"split_manifest_{version_tag}.json",
    )
    compact_split = {k: v for k, v in split_meta.items() if k not in ("train_groups", "val_groups", "test_groups")}

    # Realistic inference check: drop q11..q14 on held-out test to simulate 10-Q-only requests
    df_test_10q = df_test.copy()
    for col in OPTIONAL_NUMERIC_FEATURES:
        df_test_10q[col] = np.nan

    candidates = ("dummy", "logistic_regression", "random_forest", "xgboost")
    baseline_acc: float | None = None
    models_out: dict[str, Any] = {}

    single_row = df_test[list(FEATURE_COLUMNS)].iloc[[0]].copy()
    batch_rows = df_test[list(FEATURE_COLUMNS)].iloc[:256].copy()

    for algo in candidates:
        t0 = time.perf_counter()
        bundle = train_candidate_model(df_train, algorithm=algo, seed=seed)
        train_sec = round(time.perf_counter() - t0, 4)

        val_eval = evaluate_classifier(
            bundle,
            df_val,
            split_name="validation",
            dataset_provenance=prep_report["provenance"],
            dataset_sha256=prep_report["source_sha256"],
            baseline_accuracy=baseline_acc,
        )

        t_eval0 = time.perf_counter()
        test_eval = evaluate_classifier(
            bundle,
            df_test,
            split_name="held_out_test",
            dataset_provenance=prep_report["provenance"],
            dataset_sha256=prep_report["source_sha256"],
            baseline_accuracy=baseline_acc,
        )
        eval_sec = round(time.perf_counter() - t_eval0, 4)

        test_10q_eval = evaluate_classifier(
            bundle,
            df_test_10q,
            split_name="held_out_test_10q_only",
            dataset_provenance=prep_report["provenance"],
            dataset_sha256=prep_report["source_sha256"],
            baseline_accuracy=baseline_acc,
        )

        if algo == "dummy":
            baseline_acc = test_eval["metrics"]["accuracy"]

        artifact_meta = save_experimental_artifact(
            bundle,
            artifacts_dir / algo / version_tag,
            artifact_name=f"survey_{algo}",
            metadata={
                "split": compact_split,
                "split_manifest_path": str(manifest_path),
                "dataset_sha256": prep_report["source_sha256"],
                "validation_eval": val_eval["metrics"],
            },
        )
        artifact_path = Path(artifact_meta["artifact_path"])
        size_kb = round(artifact_path.stat().st_size / 1024, 2)

        # Measure load time & inference latency
        t_load0 = time.perf_counter()
        loaded = joblib.load(artifact_path)
        load_ms = round((time.perf_counter() - t_load0) * 1000, 3)

        pipe = loaded["pipeline"]
        for _ in range(5):
            pipe.predict(single_row)

        t_s0 = time.perf_counter()
        for _ in range(50):
            pipe.predict(single_row)
        single_ms = round(((time.perf_counter() - t_s0) / 50) * 1000, 3)

        t_b0 = time.perf_counter()
        for _ in range(10):
            pipe.predict(batch_rows)
        batch_ms = round(((time.perf_counter() - t_b0) / 10) * 1000, 3)

        # Robustness checks: min/max/balanced/perturbation
        robustness = {}
        for case_name, vals in [("min_1", [1.0] * 14), ("max_5", [5.0] * 14), ("neutral_3", [3.0] * 14)]:
            preds = {}
            for cat in ("STEM", "CREATIVE", "FINANCE", "MEDICAL"):
                row = pd.DataFrame([{"category": cat, **{f"q{i}": v for i, v in enumerate(vals, 1)}}])
                pred_idx = int(pipe.predict(row)[0])
                preds[cat] = str(loaded["label_encoder"].inverse_transform([pred_idx])[0])
            robustness[case_name] = preds

        # Perturbation stability (+1 on q1 for 100 test rows)
        perturbed = df_test[list(FEATURE_COLUMNS)].iloc[:100].copy()
        perturbed["q1"] = np.clip(perturbed["q1"].astype(float) + 1.0, 1.0, 5.0)
        base_preds = pipe.predict(df_test[list(FEATURE_COLUMNS)].iloc[:100])
        pert_preds = pipe.predict(perturbed)
        robustness["perturbation_stability_100"] = round(float(np.mean(base_preds == pert_preds)), 4)

        # Rule-engine agreement on first 200 test rows
        agreements = 0
        for _, r in df_test.iloc[:200].iterrows():
            answers = [float(r[f"q{i}"]) for i in range(1, 15)]
            sc = calculate_score(r["category"], answers)
            rule_top = generate_recommendations(r["category"], sc)["careers"][0]
            ml_idx = int(pipe.predict(pd.DataFrame([r[list(FEATURE_COLUMNS)].to_dict()]))[0])
            ml_label = str(loaded["label_encoder"].inverse_transform([ml_idx])[0])
            if ml_label.lower() == rule_top.lower():
                agreements += 1
        rule_agreement = round(agreements / 200, 4)

        bench = {
            "train_time_sec": train_sec,
            "eval_time_sec": eval_sec,
            "artifact_size_kb": size_kb,
            "load_time_ms": load_ms,
            "single_inference_ms": single_ms,
            "batch_256_inference_ms": batch_ms,
        }

        eval_path = eval_dir / f"{algo}_{version_tag}_evaluation.json"
        eval_path.write_text(json.dumps(test_eval, indent=2), encoding="utf-8")

        if algo != "dummy":
            register_experimental_model(
                f"survey_classifier_{algo}",
                version_tag,
                artifact_path=str(artifact_path.relative_to(REPO_ROOT)),
                sha256=artifact_meta["sha256"],
                algorithm=algo,
                feature_schema_version=bundle["feature_schema_version"],
                dataset_fingerprint=prep_report["source_sha256"],
                dataset_provenance=prep_report["provenance"],
                training_config={
                    "seed": seed,
                    "hyperparameters": bundle["hyperparameters"],
                    "split": compact_split,
                    "benchmarks": bench,
                },
                evaluation_report=test_eval,
            )

        models_out[algo] = {
            "artifact_sha256": artifact_meta["sha256"],
            "validation_metrics": val_eval["metrics"],
            "test_metrics": test_eval["metrics"],
            "test_10q_only_metrics": test_10q_eval["metrics"],
            "calibration": test_eval["calibration"],
            "per_category": test_eval["per_category"],
            "benchmarks": bench,
            "robustness": robustness,
            "rule_engine_agreement_200": rule_agreement,
        }

    # CWI formula vs historical xgb_cwi_pipeline comparison on recovered cwi_dataset_30000.xlsx (if present)
    cwi_comparison: dict[str, Any] = {"available": False}
    cwi_xlsx = REPO_ROOT / "data" / "recovered" / "CAREERWAVEE" / "data" / "cwi_dataset_30000.xlsx"
    cwi_pkl = API_DIR / "models" / "xgb_cwi" / "v1" / "xgb_cwi_pipeline.pkl"
    if cwi_xlsx.is_file() and cwi_pkl.is_file():
        cwi_df = pd.read_excel(cwi_xlsx)
        cwi_pipe = joblib.load(cwi_pkl)
        feat_cols = list(cwi_pipe.feature_names_in_)
        cwi_eval = evaluate_regressor(
            cwi_pipe,
            cwi_df[feat_cols],
            cwi_df["cwi"].to_numpy(dtype=float),
            dataset_provenance="SYNTHETIC_FORMULA_CWI_30000",
            dataset_sha256="92d2f662faf1b530608cca718a4cad103649a1d7700f127fd067673d258d44e5",
            algorithm="legacy_xgb_cwi_pipeline",
        )
        cwi_comparison = {"available": True, **cwi_eval}

    summary = {
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "machine": platform.machine(),
            "scikit_learn": sklearn.__version__,
            "xgboost": xgboost.__version__,
            "peak_rss_mb": _rss_mb(),
        },
        "preparation": prep_report,
        "split": compact_split,
        "split_manifest": str(manifest_path),
        "models": models_out,
        "cwi_comparison": cwi_comparison,
    }
    summary_path = eval_dir / f"benchmark_summary_{version_tag}.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    out = run_benchmark(REPO_ROOT / "data" / "generated" / "synthetic_survey_v1.csv")
    print(json.dumps({
        "environment": out["environment"],
        "split": out["split"],
        "models": {
            k: {
                "val": v["validation_metrics"],
                "test": v["test_metrics"],
                "test_10q": v["test_10q_only_metrics"],
                "benchmarks": v["benchmarks"],
                "rule_agreement": v["rule_engine_agreement_200"],
                "perturbation_stability": v["robustness"]["perturbation_stability_100"],
            }
            for k, v in out["models"].items()
        },
        "cwi_comparison": out["cwi_comparison"],
    }, indent=2))
