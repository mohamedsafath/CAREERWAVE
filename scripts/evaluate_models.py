#!/usr/bin/env python3
"""Evaluate a saved experimental CareerWave classifier bundle strictly on held-out records."""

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
from ml.splitting import filter_split_from_manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--split-manifest", type=Path, default=None, help="Path to split_manifest_*.json for held-out isolation.")
    parser.add_argument("--split-name", default="held_out_test", choices=["validation", "held_out_test"])
    parser.add_argument("--allow-unsplit-external", action="store_true", help="Explicitly evaluate an external unseen dataset without a split manifest.")
    args = parser.parse_args()

    bundle = joblib.load(args.model)
    df, prep = load_and_prepare_dataset(args.dataset)

    if args.split_manifest is not None:
        df_eval = filter_split_from_manifest(
            df,
            dataset_sha256=prep["source_sha256"],
            manifest_path=args.split_manifest,
            split_name=args.split_name,
        )
    elif args.allow_unsplit_external:
        df_eval = df
    else:
        raise SystemExit(
            "Refusing to evaluate on full dataset without --split-manifest "
            "(pass --split-manifest or --allow-unsplit-external for unseen external data)."
        )

    report = evaluate_classifier(
        bundle,
        df_eval,
        split_name=args.split_name,
        dataset_provenance=prep["provenance"],
        dataset_sha256=prep["source_sha256"],
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
