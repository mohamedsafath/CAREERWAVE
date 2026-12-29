# Scout AI & External Provider Reliability

## 1. Hardening in `services/llm_client.py`
- Added configurable bounded timeout (`CAREERWAVE_LLM_TIMEOUT_SECONDS`, default `15.0`s) and `max_retries=1` to `Groq(...)` clients in both `call_llm()` and `stream_llm()`.
- Guarded against empty or whitespace-only provider responses so they fall through to OpenAI fallback or deterministic offline guidance.
- Logged exception class names (`type(e).__name__`) without exposing API keys or raw upstream payloads.
- Preserved `sanitize_and_wrap_prompt()` prompt-injection delimiters (`<<<user_content>>>`).

## 2. Endpoint Error Semantics
- `/api/scout` returns `400` (`VALIDATION_ERROR`) for empty/oversized messages, `415` (`UNSUPPORTED_MEDIA_TYPE`) for non-JSON requests, `200` for valid AI or offline fallback responses, and `500` (`SCOUT_ERROR`) on unexpected exceptions.
