#!/usr/bin/env python3
"""
================================================================================
LibreChat Tools — Unified Master CLI Entrypoint (main.py)
Part of the Debian Dev Suite (Zero Telemetry, 100% Localhost Isolated)
================================================================================

ABOUT THIS FILE:
  Unified single entrypoint aggregating all LibreChat migration, organization,
  media recovery, full-text search, and batch maintenance utilities located in
  Setup-Libre-Chat/tools/ (backed modularly by the `librechat_tools` package).

  Existing standalone wrapper scripts (`batch-folder-organizer.py`,
  `fix-chatgpt-images.py`, `gemini-to-librechat.py`, `toggle-meilisearch.sh`)
  remain 100% functional for backward compatibility, while this file exposes
  everything through one consistent CLI (`python3 tools/main.py <command>`).

AVAILABLE SUBCOMMANDS:
  1. folders (aliases: folder, organize, search)
     -> Organizes LibreChat conversations into sidebar project folders & tags,
        pre-prefixes JSON exports, or runs fast offline message/title search.
  2. images (aliases: image, img, chatgpt-images)
     -> Audits MongoDB image pointers, extracts image assets from ChatGPT export
        ZIPs/directories, links static `/images/` URLs, or pre-processes JSONs.
  3. gemini (aliases: migrate, takeout, convert)
     -> Converts Google Gemini / Takeout (JSON, HTML, AI Studio, Markdown)
        archives into LibreChat-importable ChatGPT/Claude JSON schemas.
  4. meilisearch (aliases: meili, search-engine)
     -> Enables, disables, or audits the local 127.0.0.1:7700 MeiliSearch engine
        (zero telemetry) via `toggle-meilisearch.sh`.

CLI QUICK HELP & EXAMPLES:
  # Show top-level help and all subcommands:
  python3 main.py --help
  python3 main.py <subcommand> --help

  # [folders] Inspect folders, search chats, or group conversations:
  python3 main.py folders --list
  python3 main.py folders --search "quantum"
  python3 main.py folders --clear-search
  python3 main.py folders --folder "Work" --match "python|docker" --prefix-title
  python3 main.py folders --file ~/Downloads/conversations.json --folder "Work"

  # [images] Audit, extract, or relink ChatGPT/Gemini attached images:
  python3 main.py images --status
  python3 main.py images --from-zip ~/Downloads/chatgpt_export.zip
  python3 main.py images --from-dir ~/Downloads/chatgpt_extracted/
  python3 main.py images --link-db --clean-placeholders
  python3 main.py images --prepare-file conversations.json -o conversations_fixed.json

  # [gemini] Convert Gemini / Google Takeout exports into LibreChat JSON:
  python3 main.py gemini -i ~/Downloads/Takeout/ -o conversations_gemini.json -f "Gemini"
  python3 main.py gemini -i MyActivity.json -o conversations_gemini.json --format chatgpt

  # [meilisearch] Toggle native LibreChat Ctrl+K full-text search:
  python3 main.py meilisearch --status
  python3 main.py meilisearch --enable
  python3 main.py meilisearch --disable
================================================================================
"""

import argparse
import subprocess
import sys
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

# Ensure Setup-Libre-Chat/tools directory is resolvable even when invoked from another cwd
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from librechat_tools.cli.chatgpt_images_cli import main as chatgpt_images_main  # noqa: E402
from librechat_tools.cli.folder_organizer_cli import main as folder_organizer_main  # noqa: E402
from librechat_tools.cli.gemini_migrator_cli import main as gemini_migrator_main  # noqa: E402
from librechat_tools.common.colors import BOLD, CYAN, RESET, print_fail  # noqa: E402


# ------------------------------------------------------------------------------
# Subcommand Handlers (each wraps one tool with documented options & routing)
# ------------------------------------------------------------------------------

def run_folders_command(args_list: List[str]) -> None:
    """
    Subcommand: `folders` (Batch Folder, Tag & Search Organizer)

    Supported flags forwarded to `librechat_tools.cli.folder_organizer_cli.main`:
      --list (-l)                  : Show all sidebar project folders, bookmark tags & unassigned counts
      --search (-s) QUERY          : Search messages/titles across all chats (or within --in-folder)
      --in-folder NAME             : Restrict --search scope to a single project folder
      --bookmark TAG               : Custom temporary bookmark label for search matches
      --clear-search [TAG]         : Remove temporary '🔍 ...' search bookmark tags
      --file (-f) PATH             : Pre-prefix a ChatGPT/Claude conversations.json before UI import
      --output (-o) PATH           : Custom output JSON file path (pre-import mode)
      --folder (-F) NAME           : Create/assign a LibreChat project folder & tag in MongoDB
      --all-untagged (-u)          : Apply --folder to all currently unassigned chats
      --match (-m) REGEX           : Apply --folder to chats whose title matches regex
      --prefix-title (-p)          : Also prepend '[Folder] ' to matched chat titles in MongoDB
      --remove-folder NAME         : Delete folder shell and return chats to unassigned root
      --delete-folder NAME         : PERMANENTLY delete folder shell and all chats inside it
      --delete-chats NAME          : PERMANENTLY delete all chats in folder (use --keep-folder to keep shell)
      --yes (-y)                   : Skip confirmation prompts for destructive operations
    """
    # Inject logical program name so subcommand `--help` shows `main.py folders` naturally
    folder_organizer_main(args_list)


def run_images_command(args_list: List[str]) -> None:
    """
    Subcommand: `images` (ChatGPT / Gemini Attached Image Restorer & Linker)

    Supported flags forwarded to `librechat_tools.cli.chatgpt_images_cli.main`:
      --status                     : Audit resolved vs raw JSON pointers & base64 images in MongoDB
      --from-zip PATH              : Extract images from a ChatGPT .zip archive & link MongoDB messages
      --from-dir PATH              : Copy images from an extracted folder & link MongoDB messages
      --link-db (--scan-mongo)     : Match existing disk assets to MongoDB messages & extract inline base64
      --clean-placeholders         : Convert unresolved asset blocks into readable Markdown callouts
      --prepare-file PATH          : Patch image_asset_pointer entries inside conversations.json pre-import
      --output (-o) PATH           : Custom output path when using --prepare-file
      --images-dir PATH            : Override destination LibreChat public/images directory
      --dry-run                    : Preview disk/MongoDB changes without writing modifications
      --yes (-y)                   : Skip interactive confirmation prompts
    """
    chatgpt_images_main(args_list)


def run_gemini_command(args_list: List[str]) -> None:
    """
    Subcommand: `gemini` (Google Gemini & Takeout to LibreChat Converter)

    Supported flags forwarded to `librechat_tools.cli.gemini_migrator_cli.main`:
      -i, --input PATH             : Input file (MyActivity.json/html, AI Studio) or Takeout directory (required)
      -o, --output PATH            : Destination JSON filename (default: conversations_gemini.json)
      -f, --folder LABEL           : Folder title prefix '[LABEL] Title' (default: 'Gemini')
      -m, --model NAME             : Model label assigned to assistant messages (default: 'Gemini')
      --format {chatgpt,claude}    : Output conversation schema format (default: 'chatgpt')
      --images-dir PATH            : Directory where extracted Takeout images are copied
    """
    gemini_migrator_main(args_list)


def run_meilisearch_command(args_list: List[str]) -> None:
    """
    Subcommand: `meilisearch` (Optional Native Full-Text Search Engine Toggle)

    Supported flags forwarded to `Setup-Libre-Chat/tools/toggle-meilisearch.sh`:
      --enable, enable             : Start 127.0.0.1:7700 MeiliSearch (MEILI_NO_ANALYTICS=true)
      --disable, disable           : Stop MeiliSearch to reclaim ~200 MB RAM
      --status, status             : Check MeiliSearch service state and RAM footprint
      --help, -h                   : Display toggle-meilisearch.sh usage banner
    """
    toggle_script = SCRIPT_DIR / "toggle-meilisearch.sh"
    if not toggle_script.is_file():
        print_fail(f"Helper script not found: {toggle_script}")
        sys.exit(1)

    normalized: List[str] = []
    alias_map = {
        "enable": "--enable",
        "start": "--enable",
        "on": "--enable",
        "disable": "--disable",
        "stop": "--disable",
        "off": "--disable",
        "status": "--status",
        "help": "--help",
    }
    for token in (args_list or ["--status"]):
        normalized.append(alias_map.get(token.lower(), token))

    res = subprocess.run(["bash", str(toggle_script)] + normalized, cwd=str(SCRIPT_DIR.parent))
    sys.exit(res.returncode)


# Registry mapping primary command names (and aliases) -> (handler, summary)
COMMAND_REGISTRY: Dict[str, Tuple[Callable[[List[str]], None], str]] = {
    "folders": (run_folders_command, "Organize LibreChat folders/tags & search across chats"),
    "images": (run_images_command, "Audit, extract, or link ChatGPT/Gemini attached images"),
    "gemini": (run_gemini_command, "Convert Google Gemini / Takeout exports to LibreChat JSON"),
    "meilisearch": (run_meilisearch_command, "Enable, disable, or inspect local MeiliSearch (127.0.0.1:7700)"),
}

COMMAND_ALIASES: Dict[str, str] = {
    "folder": "folders",
    "organize": "folders",
    "search": "folders",
    "image": "images",
    "img": "images",
    "chatgpt-images": "images",
    "migrate": "gemini",
    "takeout": "gemini",
    "convert": "gemini",
    "meili": "meilisearch",
    "search-engine": "meilisearch",
}


def build_top_parser() -> argparse.ArgumentParser:
    """
    Build the top-level CLI parser showing full usage documentation, command summary,
    and per-subcommand example invocations.
    """
    usage_epilog = f"""{BOLD}Subcommands & Aliases:{RESET}
  {CYAN}folders{RESET}       (folder, organize, search)   Batch-organize folders/tags, pre-tag JSON, search chats
  {CYAN}images{RESET}        (image, img, chatgpt-images) Audit MongoDB media, extract ZIP/dir images, link `/images/`
  {CYAN}gemini{RESET}        (migrate, takeout, convert)  Convert Google Takeout/Gemini exports to LibreChat JSON
  {CYAN}meilisearch{RESET}   (meili, search-engine)       Manage local full-text search on 127.0.0.1:7700

{BOLD}Detailed Command Examples:{RESET}
  # 1. Inspect folders & search conversations (folders):
  python3 main.py folders --list
  python3 main.py folders --search "python" --in-folder "Work"
  python3 main.py folders --folder "Work" --match "python|docker" --prefix-title
  python3 main.py folders --clear-search

  # 2. Restore & link ChatGPT / Gemini attached images (images):
  python3 main.py images --status
  python3 main.py images --from-zip ~/Downloads/chatgpt_export.zip
  python3 main.py images --link-db --clean-placeholders
  python3 main.py images --prepare-file conversations.json -o conversations_fixed.json

  # 3. Migrate Google Gemini / Takeout exports (gemini):
  python3 main.py gemini -i ~/Downloads/Takeout/ -o conversations_gemini.json -f "Gemini"
  python3 main.py gemini -i MyActivity.html -o conversations_gemini.json --format chatgpt

  # 4. Toggle optional full-text MeiliSearch engine (meilisearch):
  python3 main.py meilisearch --status
  python3 main.py meilisearch --enable

  # Inspect full flags for any subcommand:
  python3 main.py folders --help
  python3 main.py images --help
  python3 main.py gemini --help
  python3 main.py meilisearch --help
"""
    parser = argparse.ArgumentParser(
        prog="main.py",
        description=(
            "LibreChat Tools Unified CLI — Folders, Search, ChatGPT Images, Gemini Migrator, "
            "and MeiliSearch Engine (100% Localhost & Zero Telemetry)."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=usage_epilog,
        add_help=True,
    )
    parser.add_argument(
        "--version",
        "-v",
        action="version",
        version=f"LibreChat Tools Unified CLI v{__import__('librechat_tools').__version__} (Debian Dev Suite — 0 Telemetry)",
    )
    parser.add_argument(
        "command",
        nargs="?",
        help="Subcommand to execute: folders | images | gemini | meilisearch",
    )
    return parser


def main(args_list: Optional[List[str]] = None) -> None:
    """
    Dispatch CLI invocation to the matching LibreChat utility subcommand.

    Supports passing subcommand arguments cleanly without swallowing `--help` or `-h`
    intended for `folders`, `images`, `gemini`, or `meilisearch`.
    """
    argv = list(sys.argv[1:] if args_list is None else args_list)

    # Top-level help / empty args / --version handling before subcommand passthrough
    if not argv or argv[0] in ("-h", "--help", "help"):
        build_top_parser().print_help()
        return

    if argv[0] in ("-v", "--version"):
        build_top_parser().parse_args(argv[:1])
        return

    raw_cmd = argv[0].lower()
    sub_args = argv[1:]
    canonical_cmd = COMMAND_ALIASES.get(raw_cmd, raw_cmd)

    if canonical_cmd not in COMMAND_REGISTRY:
        print_fail(f"Unknown subcommand: '{argv[0]}'")
        print()
        build_top_parser().print_help()
        sys.exit(2)

    handler, _ = COMMAND_REGISTRY[canonical_cmd]
    handler(sub_args)


if __name__ == "__main__":
    main()
