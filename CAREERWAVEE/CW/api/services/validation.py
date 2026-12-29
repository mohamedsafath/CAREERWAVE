"""
Centralized input validation and standardized JSON error responses for CareerWave.
"""

from __future__ import annotations

import math
from typing import Any, Optional

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException


class ValidationError(ValueError):
    """Raised when request input fails schema, type, length, or range validation."""

    def __init__(self, field: str, message: str):
        super().__init__(message)
        self.field = field
        self.message = message


def api_error(
    code: str,
    message: str,
    status: int = 400,
    details: Optional[dict[str, Any]] = None,
):
    """Return a standardized JSON error response compatible with legacy `message` readers."""
    payload = {
        "success": False,
        "message": message,
        "error": {
            "code": code,
            "message": message,
            "details": details or {},
        },
    }
    return jsonify(payload), status


def parse_json_object(*, required: bool = True) -> tuple[Optional[dict[str, Any]], Optional[tuple]]:
    """
    Safely parse a JSON object from the current Flask request.
    Returns (data_dict, None) on success, or (None, (response, status_code)) on failure.
    """
    raw_bytes = request.get_data(cache=True) or b""
    if not request.is_json:
        if raw_bytes.strip() or required:
            return None, api_error(
                "UNSUPPORTED_MEDIA_TYPE",
                "Content-Type must be application/json",
                415,
            )
        return {}, None

    data = request.get_json(silent=True)
    if data is None:
        if not raw_bytes.strip() and not required:
            return {}, None
        return None, api_error("INVALID_JSON", "Malformed JSON request body", 400)

    if not isinstance(data, dict):
        return None, api_error(
            "VALIDATION_ERROR",
            "Request body must be a JSON object",
            400,
        )

    if required and not data:
        return None, api_error("VALIDATION_ERROR", "Request body cannot be empty", 400)

    return data, None


def validate_string(
    value: Any,
    field: str,
    *,
    required: bool = True,
    min_len: int = 1,
    max_len: int = 1000,
    strip: bool = True,
) -> str:
    """Validate a string field with length bounds."""
    if value is None:
        if required:
            raise ValidationError(field, f"'{field}' is required")
        return ""
    if not isinstance(value, str):
        raise ValidationError(field, f"'{field}' must be a string")
    text = value.strip() if strip else value
    if required and len(text) < min_len:
        raise ValidationError(field, f"'{field}' must be at least {min_len} characters")
    if len(text) > max_len:
        raise ValidationError(field, f"'{field}' must be at most {max_len} characters")
    return text


def validate_bounded_number(
    value: Any,
    field: str,
    *,
    min_val: float = 0.0,
    max_val: float = 100.0,
    default: Optional[float] = None,
) -> float:
    """Validate a finite numeric field within [min_val, max_val], rejecting booleans and NaN/Inf."""
    if value is None or value == "":
        if default is not None:
            return float(default)
        raise ValidationError(field, f"'{field}' is required")
    if isinstance(value, bool):
        raise ValidationError(field, f"'{field}' must be a number")
    try:
        num = float(value)
    except (TypeError, ValueError):
        raise ValidationError(field, f"'{field}' must be a valid number")
    if not math.isfinite(num):
        raise ValidationError(field, f"'{field}' must be finite")
    if num < min_val or num > max_val:
        raise ValidationError(field, f"'{field}' must be between {min_val} and {max_val}")
    return num


def validate_int_id(value: Any, field: str = "id") -> int:
    """Validate a positive integer identifier."""
    if isinstance(value, bool) or value is None:
        raise ValidationError(field, f"'{field}' must be a positive integer")
    try:
        num = int(value)
    except (TypeError, ValueError):
        raise ValidationError(field, f"'{field}' must be a positive integer")
    if num <= 0:
        raise ValidationError(field, f"'{field}' must be greater than 0")
    return num


def _wants_json_error() -> bool:
    if request.path.startswith("/api/"):
        return True
    if request.is_json:
        return True
    accept = request.headers.get("Accept", "")
    return "application/json" in accept and "text/html" not in accept


def register_error_handlers(app: Flask) -> None:
    """Register consistent JSON error handlers on the Flask application."""

    @app.errorhandler(ValidationError)
    def _handle_validation_error(err: ValidationError):
        return api_error(
            "VALIDATION_ERROR",
            err.message,
            400,
            details={"field": err.field},
        )

    @app.errorhandler(HTTPException)
    def _handle_http_exception(err: HTTPException):
        status = err.code or 500
        code_map = {
            400: "BAD_REQUEST",
            401: "UNAUTHORIZED",
            403: "FORBIDDEN",
            404: "NOT_FOUND",
            405: "METHOD_NOT_ALLOWED",
            409: "CONFLICT",
            413: "PAYLOAD_TOO_LARGE",
            415: "UNSUPPORTED_MEDIA_TYPE",
            429: "RATE_LIMIT_EXCEEDED",
            503: "SERVICE_UNAVAILABLE",
        }
        if _wants_json_error() or status in (405, 413, 415):
            return api_error(
                code_map.get(status, "HTTP_ERROR"),
                err.description or "Request error",
                status,
            )
        return err

    @app.errorhandler(Exception)
    def _handle_unexpected_exception(err: Exception):
        app.logger.exception("Unhandled exception on %s %s", request.method, request.path)
        return api_error(
            "INTERNAL_ERROR",
            "An internal error occurred",
            500,
        )
