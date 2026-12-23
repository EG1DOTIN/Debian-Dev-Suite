"""
CLI argument parsing and ThreadingHTTPServer lifecycle for Easy Hindi Typing.
"""

import argparse
import sys
import webbrowser
from http.server import ThreadingHTTPServer

from .config import DEFAULT_HOST, DEFAULT_PORT, resolve_web_directory
from .handler import create_handler_class
from .network import find_available_port, is_easy_hindi_instance, is_port_in_use, open_browser_later


def build_parser() -> argparse.ArgumentParser:
    """Create CLI argument parser for the offline Hinglish web server."""
    parser = argparse.ArgumentParser(description="Easy Hindi Typing Localhost Server")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Port to bind (default: 8765)")
    parser.add_argument("--host", default=DEFAULT_HOST, help="Host to bind (default: 127.0.0.1)")
    parser.add_argument("--web-dir", default=None, help="Directory containing static web assets")
    parser.add_argument("--no-browser", action="store_true", help="Do not automatically open the default browser")
    return parser


def _format_url_host(host: str) -> str:
    """Bracket IPv6 literals when formatting HTTP URLs."""
    return f"[{host}]" if ":" in host and not host.startswith("[") else host


def serve_app(args: argparse.Namespace) -> None:
    """Start the hardened loopback HTTP server and block until Ctrl+C."""
    if args.host not in ("127.0.0.1", "localhost", "::1"):
        print(
            f"[EasyHindiTyping] ERROR: Refusing to bind to non-loopback host '{args.host}'. "
            "Debian Dev Suite requires strict loopback binding (127.0.0.1, localhost, or ::1).",
            file=sys.stderr,
        )
        sys.exit(1)

    web_dir = resolve_web_directory(args.web_dir)
    handler_cls = create_handler_class(web_dir)
    url_host = _format_url_host(args.host)

    port = args.port
    if is_port_in_use(port, args.host):
        if is_easy_hindi_instance(port, args.host):
            print(f"[EasyHindiTyping] Easy Hindi Typing is already active on {args.host}:{port}.")
            url = f"http://{url_host}:{port}"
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
        server = ThreadingHTTPServer((args.host, port), handler_cls)
    except OSError as err:
        print(f"[EasyHindiTyping] Error binding to {args.host}:{port}: {err}")
        alt_port = find_available_port(port + 1, args.host)
        if not alt_port:
            sys.exit(1)
        port = alt_port
        server = ThreadingHTTPServer((args.host, port), handler_cls)

    url = f"http://{url_host}:{port}"
    print("=" * 60)
    print("  EASY HINDI TYPING — LOCALHOST APP")
    print(f"  URL: {url}")
    print(f"  Serving Directory: {web_dir}")
    print(f"  Security: Bound strictly to {args.host} (Localhost Only)")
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
