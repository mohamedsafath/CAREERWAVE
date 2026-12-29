# Rule-Based vs. Experimental ML Disagreement Analysis

- **Observed Agreement (~28.0%–28.5% on 200 test rows):**
  1. **Coarse Score Bands vs. 20-Class Taxonomy:** The rule engine (`recommender.py`) maps weighted score into 3 broad bands per domain (`>=4.0`, `3.0–4.0`, `<3.0`), returning a single default top career per band, whereas the experimental classifier distinguishes 5 fine-grained roles per domain.
  2. **Naming & Alias Differences:** Partially resolved via `career_contracts.CAREER_ALIASES` (e.g., `UI/UX Designer` -> `UX Designer`, `CFA` -> `CA/CFA`), though distinct roles like `Software Engineer` vs `Data Scientist` represent genuine granularity differences.
  3. **Resolution Policy:** On disagreement, authoritative rule-based guidance is preserved (`decision_source: "RULE"`), `disagreement: true` and `disagreement_note` are returned, and neither output is presented as a scientifically guaranteed career assignment.
