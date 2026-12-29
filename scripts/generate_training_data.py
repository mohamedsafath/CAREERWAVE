#!/usr/bin/env python3
"""Generate a deterministic, non-demographic synthetic survey dataset (gitignored output)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
API_DIR = REPO_ROOT / "CAREERWAVEE" / "CW" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from ml.data_preparation import generate_synthetic_survey_dataset, sha256_file


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=240)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path, default=REPO_ROOT / "data" / "generated" / "synthetic_survey_smoke.csv")
    args = parser.parse_args()

    df = generate_synthetic_survey_dataset(n_samples=args.samples, seed=args.seed)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.output, index=False)
    print(json.dumps({
        "output": str(args.output),
        "rows": int(len(df)),
        "columns": list(df.columns),
        "seed": args.seed,
        "provenance": "SYNTHETIC_RULE_APPROXIMATION",
        "sha256": sha256_file(args.output),
    }, indent=2))


if __name__ == "__main__":
    main()
