"""
ANSI escape code to styled HTML span converter for the embedded console.
"""

import html
import re


class ANSIColorConverter:
    """Translates ANSI SGR color sequences into safe HTML formatted spans."""

    ANSI_MAP = {
        "30": "#64748b", "31": "#f43f5e", "32": "#34d399", "33": "#fbbf24",
        "34": "#60a5fa", "35": "#e879f9", "36": "#22d3ee", "37": "#f8fafc",
        "90": "#94a3b8", "91": "#fb7185", "92": "#4ade80", "93": "#fde047",
        "94": "#93c5fd", "95": "#f472b6", "96": "#67e8f9", "97": "#ffffff",
    }

    @classmethod
    def to_html(cls, text: str) -> str:
        """Convert raw terminal text containing ANSI codes into HTML-escaped rich spans."""
        safe_text = html.escape(text).replace("\r\n", "\n").replace("\r", "")
        state = {"span_open": False}

        def replace_ansi(match: re.Match) -> str:
            raw = match.group(1)
            if not raw:
                if state["span_open"]:
                    state["span_open"] = False
                    return "</span>"
                return ""
            codes = raw.split(";")
            prefix = ""
            styles = []
            for code in codes:
                code = code.strip()
                if code in ("", "0"):
                    if state["span_open"]:
                        prefix += "</span>"
                        state["span_open"] = False
                    styles.clear()
                elif code == "1":
                    styles.append("font-weight:bold")
                elif code in cls.ANSI_MAP:
                    styles.append(f"color:{cls.ANSI_MAP[code]}")
            if styles:
                if state["span_open"]:
                    prefix += "</span>"
                state["span_open"] = True
                return f"{prefix}<span style=\"{';'.join(styles)}\">"
            return prefix

        converted = re.sub(r"\033\[([0-9;]*)m", replace_ansi, safe_text)
        if state["span_open"]:
            converted += "</span>"
        return re.sub(r"\033\[[0-9;?]*[a-zA-Z]", "", converted)
