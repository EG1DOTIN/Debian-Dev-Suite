"""
Localhost port probing, existing instance detection, and deferred browser launch helpers.
"""

import socket
import threading
import time
import urllib.request
import webbrowser
from typing import Optional

from .config import DEFAULT_HOST, DEFAULT_PORT


def _format_url_host(host: str) -> str:
    """Bracket IPv6 literals for HTTP URLs."""
    return f"[{host}]" if ":" in host and not host.startswith("[") else host


def is_port_in_use(port: int, host: str = DEFAULT_HOST) -> bool:
    """Return True if a TCP listener responds on (host, port) (IPv4 or IPv6)."""
    try:
        with socket.create_connection((host, port), timeout=0.5):
            return True
    except OSError:
        return False


def is_easy_hindi_instance(port: int, host: str = DEFAULT_HOST) -> bool:
    """Verify whether an occupied localhost port belongs to Easy Hindi Typing (bypassing proxies)."""
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        url_host = _format_url_host(host)
        with opener.open(f"http://{url_host}:{port}/index.html", timeout=0.8) as resp:
            body = resp.read(2048).decode("utf-8", errors="ignore")
            return "Easy Hindi Typing" in body
    except Exception:
        return False


def find_available_port(
    start_port: int = DEFAULT_PORT,
    host: str = DEFAULT_HOST,
    max_tries: int = 20,
) -> Optional[int]:
    """Find the first free TCP port starting at start_port within max_tries attempts."""
    port = start_port
    for _ in range(max_tries):
        if not is_port_in_use(port, host):
            return port
        port += 1
    return None


def open_browser_later(url: str, delay: float = 0.6) -> None:
    """Open the localhost web app in a daemon thread after server startup."""
    def _open() -> None:
        time.sleep(delay)
        print(f"[EasyHindiTyping] Opening web browser: {url}")
        webbrowser.open(url)

    thread = threading.Thread(target=_open, daemon=True)
    thread.start()
