# CareerWave ML Guardrails & Eligibility Policy

**Updated:** 2026-12-28

---

## 1. Core Guardrail Principles

1. **Model Availability ≠ Model Validity:** Loading a `.pkl` file does not imply real-world predictive accuracy.
2. **Unvalidated ML Cannot Override Authoritative Rules:** `xgb_recommendation_10000_model.pkl` was trained on synthetic data with 94.67% exact duplicates and target leakage in `score`. It is disabled by default (`CAREERWAVE_EXPERIMENTAL_ML=false`).
3. **Opt-In Experimental Mode:** Setting `CAREERWAVE_EXPERIMENTAL_ML=true` enables experimental ML inference for `STEM`, `CREATIVE`, and `FINANCE`, tagged with `"ml_experimental": true`, and still prevents ML from overriding the rule engine on conflict.
4. **Authoritative `MEDICAL` Coverage:** `MEDICAL` recommendations are always served via deterministic rule-based logic.
5. **Retired / Inactive Artifacts:**
   - `career_model.pkl` (42 features, demographic inputs, missing training dataset): **Inactive / Retired**.
   - `xgb_overall_grade_careers_model.pkl` (1 feature): **Inactive / Dead import-time load removed**.
   - `rf_cwi_pipeline.pkl`: **Missing**; `survey_engine.py` and `CareerFitScorer` deterministically use weighted scoring without noisy per-request load failures.
6. **Offline LLM Safety:** `groq_recommender.generate_career_insights()` routes through `llm_client.call_llm` and returns an explicit `OFFLINE_FALLBACK` response when no external API key is configured.
