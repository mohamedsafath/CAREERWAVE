#!/usr/bin/env python3
"""Genuine, leakage-resistant CareerWave ML training and evaluation orchestrator.

Replaces the legacy copy-only retrain_pipeline.py. Loads an explicitly supplied
dataset, validates schema/provenance, performs leakage-resistant splitting,
trains candidate models, evaluates on held-out splits, saves versioned
experimental artifacts, and updates the registry without automatic promotion.
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

from ml.data_preparation import load_and_prepare_dataset
from ml.evaluation import evaluate_classifier
from ml.registry import DEFAULT_REGISTRY_PATH, register_experimental_model
from ml.splitting import leakage_resistant_split, save_split_manifest
from ml.training import save_experimental_artifact, train_candidate_model

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("retrain_pipeline")

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_ARTIFACTS_DIR = REPO_ROOT / "artifacts" / "experimental"
DEFAULT_EVAL_DIR = REPO_ROOT / "artifacts" / "evaluation"


def run_training_pipeline(
    dataset_path: Path,
    *,
    algorithms: tuple[str, ...] = ("dummy", "logistic_regression", "random_forest", "xgboost"),
    seed: int = 42,
    test_size: float = 0.2,
    val_size: float = 0.15,
    artifacts_dir: Path = DEFAULT_ARTIFACTS_DIR,
    eval_dir: Path = DEFAULT_EVAL_DIR,
    registry_path: Path = DEFAULT_REGISTRY_PATH,
    version_tag: str = "exp-v1",
    register: bool = True,
) -> dict[str, Any]:
    """Execute end-to-end validated training and evaluation without promoting to production."""
    df_prep, prep_report = load_and_prepare_dataset(dataset_path)
    df_train, df_val, df_test, split_meta = leakage_resistant_split(
        df_prep,
        test_size=test_size,
        val_size=val_size,
        seed=seed,
    )
    manifest_path = save_split_manifest(
        split_meta,
        dataset_sha256=prep_report["source_sha256"],
        manifest_path=eval_dir / f"split_manifest_{version_tag}.json",
    )
    compact_split = {k: v for k, v in split_meta.items() if k not in ("train_groups", "val_groups", "test_groups")}

    results: dict[str, Any] = {}
    baseline_acc: float | None = None

    for algo in algorithms:
        bundle = train_candidate_model(df_train, algorithm=algo, seed=seed)
        val_eval = evaluate_classifier(
            bundle,
            df_val,
            split_name="validation",
            dataset_provenance=prep_report["provenance"],
            dataset_sha256=prep_report["source_sha256"],
            baseline_accuracy=baseline_acc,
        )
        test_eval = evaluate_classifier(
            bundle,
            df_test,
            split_name="held_out_test",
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

        eval_dir.mkdir(parents=True, exist_ok=True)
        eval_path = eval_dir / f"{algo}_{version_tag}_evaluation.json"
        eval_path.write_text(json.dumps(test_eval, indent=2), encoding="utf-8")

        if register and algo != "dummy":
            register_experimental_model(
                f"survey_classifier_{algo}",
                version_tag,
                artifact_path=artifact_meta["artifact_path"],
                sha256=artifact_meta["sha256"],
                algorithm=algo,
                feature_schema_version=bundle["feature_schema_version"],
                dataset_fingerprint=prep_report["source_sha256"],
                dataset_provenance=prep_report["provenance"],
                training_config={"seed": seed, "hyperparameters": bundle["hyperparameters"], "split": compact_split},
                evaluation_report=test_eval,
                registry_path=registry_path,
            )

        results[algo] = {
            "artifact_sha256": artifact_meta["sha256"],
            "validation_metrics": val_eval["metrics"],
            "test_metrics": test_eval["metrics"],
            "evaluation_path": str(eval_path),
        }

    return {
        "preparation": prep_report,
        "split": compact_split,
        "split_manifest_path": str(manifest_path),
        "models": results,
        "promoted": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True, help="Explicit path to validated survey CSV.")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--version", default="exp-v1")
    parser.add_argument("--no-register", action="store_true")
    args = parser.parse_args()

    summary = run_training_pipeline(
        args.dataset,
        seed=args.seed,
        version_tag=args.version,
        register=not args.no_register,
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
