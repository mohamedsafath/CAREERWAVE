# API Validation Contracts

Centralized in `CAREERWAVEE/CW/api/services/validation.py`.

## Request Size & Content-Type
- `app.config['MAX_CONTENT_LENGTH'] = 2 * 1024 * 1024` (2 MB).
- `parse_json_object(required=True)` enforces `application/json` (`415`), valid JSON syntax (`400 INVALID_JSON`), JSON object type (`400 VALIDATION_ERROR`), and non-empty body when required.

## Field Validators
- `validate_string(value, field, *, required=True, min_len=1, max_len=1000)`:
  - Chat/counselor messages (`/api/scout`, `/chat`, `/counselor/ask`, `/counselor/chat`, `/counselor/ask-question`): `1..4000` chars.
  - Resume content (`/resume/enhance`): `1..20000` chars; `section` `<=64` chars; `career` `<=128` chars.
- `validate_bounded_number(value, field, *, min_val=0.0, max_val=100.0)`: rejects `bool`, `NaN`, `Inf`, and out-of-range values.
- `validate_int_id(value, field="id")`: rejects `bool`, non-integers, and `<= 0`.
