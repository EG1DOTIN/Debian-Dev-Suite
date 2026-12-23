"""
Hardened static asset HTTP request handler strictly sandboxed to the app directory.
"""

import os
import posixpath
import sys
from http.server import SimpleHTTPRequestHandler
from typing import Type
from urllib.parse import unquote

from .config import BLOCKED_FILES, CSP_POLICY


class LocalhostRequestHandler(SimpleHTTPRequestHandler):
    """HTTP handler serving web assets from web_directory with CSP and path confinement."""

    web_directory = os.getcwd()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=self.web_directory, **kwargs)

    def _is_forbidden_path(self) -> bool:
        """Block dotfiles, Python caches/sources, desktop entries, encoded bypasses, and symlink escapes."""
        raw_path = self.path.split("?", 1)[0].split("#", 1)[0]
        decoded_once = unquote(raw_path)
        decoded_twice = unquote(decoded_once)
        # Reject null bytes and double-encoded path tricks
        if "\x00" in decoded_once or "\x00" in decoded_twice or decoded_twice != decoded_once:
            return True
        if "\\" in decoded_once:
            return True
        normalized = posixpath.normpath(decoded_once)
        parts = [p for p in decoded_once.split("/") if p]
        norm_parts = [p for p in normalized.split("/") if p]
        all_parts = set(parts) | set(norm_parts)
        if any(
            p.startswith(".")
            or p == "__pycache__"
            or p == "src"
            or p.lower().endswith((".pyc", ".py", ".sh", ".desktop"))
            for p in all_parts
        ):
            return True
        if norm_parts and norm_parts[-1] in BLOCKED_FILES:
            return True
        if parts and parts[-1] in BLOCKED_FILES:
            return True
        root_dir = os.path.realpath(self.web_directory)
        fs_path = os.path.realpath(self.translate_path(self.path))
        if fs_path != root_dir and not fs_path.startswith(root_dir + os.sep):
            return True
        return False

    def do_GET(self) -> None:
        if self._is_forbidden_path():
            self.send_error(403, "Forbidden")
            return
        super().do_GET()

    def do_HEAD(self) -> None:
        if self._is_forbidden_path():
            self.send_error(403, "Forbidden")
            return
        super().do_HEAD()

    def list_directory(self, path):
        """Disable directory browsing for all paths."""
        self.send_error(403, "Directory listing disabled")
        return None

    def end_headers(self) -> None:
        """Disable aggressive browser caching and attach strict offline security headers."""
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", CSP_POLICY)
        super().end_headers()

    def log_message(self, format: str, *args) -> None:
        sys.stderr.write(f"[EasyHindiTyping] {self.address_string()} - {format % args}\n")


def create_handler_class(web_directory: str) -> Type[LocalhostRequestHandler]:
    """Bind a concrete web_directory path to a handler subclass."""
    resolved = os.path.realpath(web_directory)

    class BoundRequestHandler(LocalhostRequestHandler):
        web_directory = resolved

    return BoundRequestHandler
