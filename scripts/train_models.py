#!/usr/bin/env python3
"""CLI wrapper to run the reproducible CareerWave ML training and evaluation pipeline."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
API_DIR = REPO_ROOT / "CAREERWAVEE" / "CW" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from retrain_pipeline import run_training_pipeline


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--version", default="exp-v1")
    parser.add_argument("--algorithms", nargs="+", default=["dummy", "logistic_regression", "random_forest", "xgboost"])
    parser.add_argument("--no-register", action="store_true")
    args = parser.parse_args()

    summary = run_training_pipeline(
        args.dataset,
        algorithms=tuple(args.algorithms),
        seed=args.seed,
        version_tag=args.version,
        register=not args.no_register,
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
