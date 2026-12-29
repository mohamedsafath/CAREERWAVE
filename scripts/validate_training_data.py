#!/usr/bin/env python3
"""Validate a CareerWave survey dataset against careerwave.survey.v1."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
API_DIR = REPO_ROOT / "CAREERWAVEE" / "CW" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from ml.dataset_validation import validate_dataframe


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--require-optional", action="store_true")
    args = parser.parse_args()

    df = pd.read_csv(args.dataset)
    report = validate_dataframe(df, require_optional_questions=args.require_optional)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
