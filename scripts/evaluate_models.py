#!/usr/bin/env python3
"""Evaluate a saved experimental CareerWave classifier bundle on an explicit CSV dataset."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import joblib

REPO_ROOT = Path(__file__).resolve().parents[1]
API_DIR = REPO_ROOT / "CAREERWAVEE" / "CW" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from ml.data_preparation import load_and_prepare_dataset
from ml.evaluation import evaluate_classifier


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--split-name", default="evaluation")
    args = parser.parse_args()

    bundle = joblib.load(args.model)
    df, prep = load_and_prepare_dataset(args.dataset)
    report = evaluate_classifier(
        bundle,
        df,
        split_name=args.split_name,
        dataset_provenance=prep["provenance"],
        dataset_sha256=prep["source_sha256"],
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
