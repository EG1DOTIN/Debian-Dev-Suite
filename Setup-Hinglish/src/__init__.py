"""
Setup-Hinglish — Python HTTP server package for Easy Hindi Typing.

Modules:
    config: Loopback host/port defaults, blocked files list, and offline CSP header.
    handler: Hardened LocalhostRequestHandler blocking dotfiles and traversal.
    network: Localhost socket probes, existing-instance verification, and browser launch.
    server: Argument parsing and ThreadingHTTPServer lifecycle management.
"""

from .config import BLOCKED_FILES, CSP_POLICY, DEFAULT_HOST, DEFAULT_PORT
from .handler import LocalhostRequestHandler, create_handler_class
from .network import find_available_port, is_easy_hindi_instance, is_port_in_use, open_browser_later
from .server import build_parser, serve_app

__all__ = [
    "BLOCKED_FILES",
    "CSP_POLICY",
    "DEFAULT_HOST",
    "DEFAULT_PORT",
    "LocalhostRequestHandler",
    "build_parser",
    "create_handler_class",
    "find_available_port",
    "is_easy_hindi_instance",
    "is_port_in_use",
    "open_browser_later",
    "serve_app",
]
