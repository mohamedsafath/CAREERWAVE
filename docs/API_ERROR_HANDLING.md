# Standardized API Error Handling

## Error Payload Structure
All standardized errors returned by `services/validation.py:api_error()` and global Flask error handlers use:

```json
{
  "success": false,
  "message": "Human-readable summary",
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Human-readable summary",
    "details": {}
  }
}
```

## Status Codes
- `400`: `VALIDATION_ERROR`, `INVALID_JSON`, `BAD_REQUEST`
- `401`: `UNAUTHORIZED`
- `403`: `FORBIDDEN`
- `404`: `NOT_FOUND`
- `405`: `METHOD_NOT_ALLOWED`
- `413`: `PAYLOAD_TOO_LARGE`
- `415`: `UNSUPPORTED_MEDIA_TYPE`
- `429`: `RATE_LIMIT_EXCEEDED`
- `500`: `INTERNAL_ERROR`, `SCOUT_ERROR`, `CHAT_ERROR` (never exposes raw exceptions or tracebacks)
- `503`: `SERVICE_UNAVAILABLE`

## Correlation & Logging
- Each request receives `g.request_id` (`X-Request-ID` response header) and `JsonFormatter` supports `request_id`, `endpoint`, `http_status`, and `error_category`.
- `/api/scout` now returns `400` on missing/oversized messages, `200` on valid AI or offline fallback replies, and `500` (`SCOUT_ERROR`) on unexpected exceptions.
