#!/usr/bin/env python3
"""Restore checksum-verified model files from Mohamed's recovery archive.

Use only the trusted original archive. This script does not unpickle any file.
Existing different files are never overwritten. Models remain gitignored.
"""
import argparse
import hashlib
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1] / "CAREERWAVEE" / "CW" / "api"
PREFIX = "CAREERWAVE/CAREERWAVEE/CW/api/"
EXPECTED = {
    "models/xgb_cwi/v1/xgb_cwi_pipeline.pkl": "b467ff5d334c451245dc2a91d6ef2fa399979439e5487ab6feca4a62f2cc701b",
    "models/career_model/v1/career_model.pkl": "659d208a84822b8eb9f8a02c2cc1e5a9fd3add093278f0450223149e76ba85c6",
    "services/career_encoder.pkl": "f83b99c1667b18185772e0596c9cd5903d41bfc613af46164be667068efdd716",
    "services/career_cat_encoder.pkl": "2beac14bc7b20e23a11e7f9b62e9cfec398a68ed13db35cc934480fb7e1797c5",
    "services/xgb_recommendation_10000_model.pkl": "7c280c25ff405177e186e81e63e826f0fca240fb40a73590f5410068437719ac",
    "services/xgb_overall_grade_careers_model.pkl": "42cb53cdd435517a2ef0835ea4112b6d5fe654ecddde1a375f9b57c6a7fa1d0f",
}


def restore(archive, root=ROOT):
    verified = {}
    with ZipFile(archive) as source:
        for name, expected in EXPECTED.items():
            data = source.read(PREFIX + name)
            if hashlib.sha256(data).hexdigest() != expected:
                raise ValueError(f"Checksum mismatch: {name}")
            path = root / name
            if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                raise ValueError(f"Refusing to overwrite different file: {path}")
            verified[path] = data
    for path, data in verified.items():
        if path.exists():
            print(f"Verified existing: {path.relative_to(root)}")
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as dest:
            dest.write(data)
        print(f"Restored: {path.relative_to(root)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    restore(parser.parse_args().archive)
