#!/usr/bin/env python3
"""
Easy Hindi Typing — Localhost Server
Part of Debian Dev Suite (100% Offline & Privacy-Focused)

Binds strictly to 127.0.0.1 (localhost) to ensure 0 external network exposure.
"""

import sys
import os
import socket
import argparse
import webbrowser
import threading
import time
import urllib.request
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765
DIRECTORY = os.path.realpath(os.path.dirname(os.path.abspath(__file__)))
BLOCKED_FILES = {"server.py", "easy-hindi-typing.desktop"}


class LocalhostRequestHandler(SimpleHTTPRequestHandler):
    """Custom request handler that serves static web assets strictly from the app directory."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DIRECTORY, **kwargs)

    def _is_forbidden_path(self) -> bool:
        req_path = self.path.split("?", 1)[0].split("#", 1)[0]
        parts = [p for p in req_path.split("/") if p]
        if any(p.startswith(".") or p == "__pycache__" or p.endswith(".pyc") for p in parts):
            return True
        if parts and parts[-1] in BLOCKED_FILES:
            return True
        fs_path = os.path.realpath(self.translate_path(self.path))
        if fs_path != DIRECTORY and not fs_path.startswith(DIRECTORY + os.sep):
            return True
        return False

    def do_GET(self):
        if self._is_forbidden_path():
            self.send_error(403, "Forbidden")
            return
        super().do_GET()

    def do_HEAD(self):
        if self._is_forbidden_path():
            self.send_error(403, "Forbidden")
            return
        super().do_HEAD()

    def list_directory(self, path):
        self.send_error(403, "Directory listing disabled")
        return None

    def end_headers(self):
        # Prevent aggressive browser caching during local edits and enforce strict offline CSP
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; connect-src 'none'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
        )
        super().end_headers()

    def log_message(self, format, *args):
        # Keep terminal output clean
        sys.stderr.write(f"[EasyHindiTyping] {self.address_string()} - {format % args}\n")


def is_port_in_use(port, host=DEFAULT_HOST):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex((host, port)) == 0


def is_easy_hindi_instance(port, host=DEFAULT_HOST):
    try:
        with urllib.request.urlopen(f"http://{host}:{port}/index.html", timeout=0.8) as resp:
            body = resp.read(2048).decode("utf-8", errors="ignore")
            return "Easy Hindi Typing" in body
    except Exception:
        return False

def find_available_port(start_port=DEFAULT_PORT, host=DEFAULT_HOST, max_tries=20):
    port = start_port
    for _ in range(max_tries):
        if not is_port_in_use(port, host):
            return port
        port += 1
    return None

def open_browser_later(url, delay=0.6):
    def _open():
        time.sleep(delay)
        print(f"[EasyHindiTyping] Opening web browser: {url}")
        webbrowser.open(url)
    t = threading.Thread(target=_open, daemon=True)
    t.start()

def main():
    parser = argparse.ArgumentParser(description="Easy Hindi Typing Localhost Server")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Port to bind (default: 8765)")
    parser.add_argument("--host", default=DEFAULT_HOST, help="Host to bind (default: 127.0.0.1)")
    parser.add_argument("--no-browser", action="store_true", help="Do not automatically open the default browser")
    args = parser.parse_args()

    if args.host not in ("127.0.0.1", "localhost", "::1"):
        print(f"[EasyHindiTyping] WARNING: Binding to non-loopback host '{args.host}' exposes the app on the network.", file=sys.stderr)

    port = args.port
    if is_port_in_use(port, args.host):
        if is_easy_hindi_instance(port, args.host):
            print(f"[EasyHindiTyping] Easy Hindi Typing is already active on {args.host}:{port}.")
            url = f"http://{args.host}:{port}"
            if not args.no_browser:
                print(f"[EasyHindiTyping] Opening browser to existing instance: {url}")
                webbrowser.open(url)
            sys.exit(0)
        alt_port = find_available_port(port + 1, args.host)
        if not alt_port:
            print(f"[EasyHindiTyping] Error: Port {port} is busy and no alternate port found.", file=sys.stderr)
            sys.exit(1)
        print(f"[EasyHindiTyping] Port {port} is used by another process; using {alt_port}.")
        port = alt_port

    try:
        server = ThreadingHTTPServer((args.host, port), LocalhostRequestHandler)
    except OSError as err:
        print(f"[EasyHindiTyping] Error binding to {args.host}:{port}: {err}")
        alt_port = find_available_port(port + 1, args.host)
        if alt_port:
            port = alt_port
            server = ThreadingHTTPServer((args.host, port), LocalhostRequestHandler)
        else:
            sys.exit(1)

    url = f"http://{args.host}:{port}"
    print("=" * 60)
    print("  EASY HINDI TYPING — LOCALHOST APP")
    print(f"  URL: {url}")
    print(f"  Serving Directory: {DIRECTORY}")
    print("  Security: Bound strictly to 127.0.0.1 (Localhost Only)")
    print("  Privacy: 100% Offline • Zero Telemetry")
    print("=" * 60)
    print("Press Ctrl+C to stop the server.\n")

    if not args.no_browser:
        open_browser_later(url)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[EasyHindiTyping] Shutting down gracefully...")
    finally:
        server.server_close()
        print("[EasyHindiTyping] Server stopped.")

if __name__ == "__main__":
    main()
