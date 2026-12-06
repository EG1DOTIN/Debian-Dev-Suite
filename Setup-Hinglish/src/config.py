"""
Security policy and network defaults for the Easy Hindi Typing localhost server.
"""

import os
from pathlib import Path

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765

BLOCKED_FILES = {"main.py", "server.py", "easy-hindi-typing.desktop", "easy-hindi-typing.sh"}

CSP_POLICY = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; connect-src 'none'; object-src 'none'; "
    "base-uri 'none'; frame-ancestors 'none'"
)


def resolve_web_directory(explicit_dir: str | None = None) -> str:
    """
    Resolve the directory containing static web assets (index.html, app.js, words.js).
    Checks an explicit --web-dir first, then ./easy-hindi-typing next to main.py,
    then the directory containing main.py directly (canonical installed layout).
    """
    if explicit_dir:
        return os.path.realpath(explicit_dir)

    app_root = Path(__file__).resolve().parent.parent
    candidate = app_root / "easy-hindi-typing"
    if (candidate / "index.html").is_file():
        return os.path.realpath(str(candidate))
    return os.path.realpath(str(app_root))
