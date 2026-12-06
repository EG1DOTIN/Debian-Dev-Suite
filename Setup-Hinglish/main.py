#!/usr/bin/env python3
"""
Easy Hindi Typing — Localhost Server Entrypoint
Part of Debian Dev Suite (100% Offline & Privacy-Focused)

Binds strictly to 127.0.0.1 (localhost) to ensure 0 external network exposure
and serves the offline Hinglish-to-Hindi web notepad from easy-hindi-typing/.
"""

import sys
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parent
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from src import build_parser, serve_app  # noqa: E402


def main() -> None:
    """Parse arguments and run the Easy Hindi Typing loopback HTTP server."""
    parser = build_parser()
    args = parser.parse_args()
    serve_app(args)


if __name__ == "__main__":
    main()
