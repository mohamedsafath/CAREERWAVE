#!/usr/bin/env python3
"""Cross-platform launcher for CAREERWAVEE Flask app."""

from __future__ import annotations

import argparse
import socket
import sys
from pathlib import Path


def _is_port_free(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        return sock.connect_ex((host, port)) != 0


def _pick_port(host: str, preferred: int, max_tries: int = 20) -> int:
    for port in range(preferred, preferred + max_tries):
        if _is_port_free(host, port):
            return port
    raise RuntimeError(
        f"No free port found in range {preferred}-{preferred + max_tries - 1}."
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Start CAREERWAVEE Flask app with automatic free-port selection."
    )
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=5050, help="Preferred start port (default: 5050)")
    parser.add_argument("--debug", action="store_true", help="Enable Flask debug mode")
    args = parser.parse_args()

    root_dir = Path(__file__).resolve().parent
    api_dir = root_dir / "CW" / "api"
    if not api_dir.exists():
        print(f"Error: API directory not found: {api_dir}", file=sys.stderr)
        return 1

    sys.path.insert(0, str(api_dir))

    try:
        from app import app  # pylint: disable=import-outside-toplevel
    except Exception as exc:  # pragma: no cover
        print(f"Error importing Flask app: {exc}", file=sys.stderr)
        return 1

    try:
        port = _pick_port(args.host, args.port)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    print("Starting CAREERWAVEE Flask app")
    print(f"URL: http://{args.host}:{port}/")
    print("Press Ctrl+C to stop")

    app.run(host=args.host, port=port, debug=args.debug)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
