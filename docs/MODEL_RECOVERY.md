# Recovered CareerWave models — local validation

Verified user-supplied CareerWave_Models.zip (10 files, 7 unique SHA-256
digests, all archive CRC checks passed). No binary artifacts are published.
Use the trusted archive only, because pickle deserialization can execute code.

## Restore privately

From the repository root, after applying the code changes:

    python3 -m pip install -r requirements.txt
    python3 scripts/restore_models.py ~/Desktop/CareerWave_Models.zip

The restore script verifies six required asset checksums before writing, refuses
to overwrite differing existing files, and does not deserialize them. Existing
Git ignore rules prevent the pickle files from being committed. Keep V2 and the
legacy model in the original archive.

## Findings

- V1 and V2 of the main career classifier are byte-identical (also identical
  to the unversioned copy). Registry training dates and accuracy claims are
  historical metadata only, not verified. Do not activate V2 as an upgrade.
- The main career bundle is an XGBoost pipeline with 37 numeric and 5 categorical
  fields, not a five-input Random Forest. A full-profile contract, provenance
  and fairness review remain necessary. Do not generate missing demographic
  information. The deployed survey code must not invoke this bundle.
- The recovered survey classifier accepts category encoding, q1–q5 and score.
  The adapter uses the existing application's weighted survey score (1–5)
  and first five responses. This integration assumption needs validation against
  the absent training data. It supports STEM, Creative and Finance only;
  Medical and invalid or unavailable inputs remain rule-based. Model confidence
  is not validated accuracy or suitability.
- The CWI pipeline uses an 11-field schema and matches the direct CWI prediction
  endpoint. The original 30,000-row dataset and Random Forest pipeline are not
  in the archive; dashboard and RF functionality remain incomplete.
- The overall-grade classifier accepts one feature; smoke-tested but not
  activated as a product feature. The legacy five-input XGBoost classifier
  predicts but emits older sklearn/XGBoost version warnings; keep inactive.
- Primary artifacts were created using sklearn 1.8.0 and XGBoost 3.2.0.
  The local Linux CPU runtime was pinned to these versions. macOS package
  installation was not tested here.

## Evidence

Python 3.12.16, sklearn 1.8.0, XGBoost 3.2.0 (CPU).
All seven unique artifacts loaded in a bounded isolated process with network
connections disabled; five predictive artifacts produced finite synthetic
smoke predictions. With the six required files restored, the selected
regression suite passed 31 tests (13 dependency PDF deprecation warnings).
Recovered survey adapter was exercised in STEM, Creative and Finance and the
direct CWI endpoint returned HTTP 200 with a finite prediction. No training
metrics, accuracy, real-world recommendations, cloud deployment or live Groq
calls were validated. A copy of the repo without models must keep passing
offline regression tests (real-model tests skip in that case).

Next: recover or create appropriately licensed, de-identified training datasets,
validate training feature definitions and models on held-out data, replace
historical metrics, validate the full UI journeys, and deploy only after review.
