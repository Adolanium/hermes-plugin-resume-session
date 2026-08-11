"""``hermes resume-session ...`` terminal surface (claude / codex / cursor)."""

from __future__ import annotations

import argparse
import json
import os
import shutil
from pathlib import Path
from typing import Any

from . import reader as reader_mod
from .runtime import READER_PATH, SOURCES

try:
    from rich.console import Console

    _console: Console | None = Console()
except Exception:  # pragma: no cover
    _console = None


def _say(*parts: Any) -> None:
    if _console is not None:
        _console.print(*parts)
    else:
        print(*parts)


def build_parser(parser: argparse.ArgumentParser) -> None:
    subs = parser.add_subparsers(dest="resume_command")

    list_p = subs.add_parser("list", help="List sessions for a cwd")
    list_p.add_argument("source", choices=SOURCES, help="claude | codex | cursor")
    list_p.add_argument("--cwd", default=None, help="Working directory (default: process cwd)")
    list_p.add_argument("--within-min", type=int, default=0, help="Only sessions within N minutes")
    list_p.add_argument("--json", action="store_true", help="Print structured JSON")

    show_p = subs.add_parser("show", help="Load one session")
    show_p.add_argument("source", choices=SOURCES, help="claude | codex | cursor")
    show_p.add_argument(
        "ref",
        nargs="?",
        default="latest",
        help="Session id, path, free text, or 'latest' (default)",
    )
    show_p.add_argument("--cwd", default=None, help="Working directory (default: process cwd)")
    show_p.add_argument("--within-min", type=int, default=0, help="Only sessions within N minutes")
    show_p.add_argument("--max-tool-chars", type=int, default=300)
    show_p.add_argument(
        "--compact",
        action="store_true",
        help="Print the pick-up card only (same shape as the agent tool default)",
    )
    show_p.add_argument("--json", action="store_true", help="Print structured JSON")

    subs.add_parser("doctor", help="Check session data paths and reader health")


def run_command(args: argparse.Namespace) -> int:
    cmd = getattr(args, "resume_command", None)
    if not cmd:
        _say(
            "usage: hermes resume-session list|show <claude|codex|cursor> [ref]\n"
            "       hermes resume-session doctor"
        )
        return 2
    handlers = {
        "list": cmd_list,
        "show": cmd_show,
        "doctor": cmd_doctor,
    }
    return handlers[cmd](args)


def _cwd(args: argparse.Namespace) -> str:
    raw = getattr(args, "cwd", None)
    if isinstance(raw, str) and raw.strip():
        return str(Path(raw).expanduser())
    return os.getcwd()


def cmd_list(args: argparse.Namespace) -> int:
    source = args.source
    cwd = _cwd(args)
    try:
        sessions = reader_mod.discover_sessions(source, cwd, args.within_min)
    except reader_mod.ReaderError as exc:
        _say(f"error: {exc}")
        return 2
    if args.json:
        print(
            json.dumps(
                {
                    "tool": source,
                    "cwd": cwd,
                    "sessions": sessions,
                    "warnings": [],
                },
                indent=2,
                ensure_ascii=True,
            )
        )
        return 0
    if not sessions:
        _say(f"No {source} sessions found for {cwd}")
        return 0
    _say(f"{source} sessions for {cwd}:")
    for session in sessions:
        title = session.get("title") or "(untitled)"
        _say(
            f"  {session['session_id']}  {session.get('updated_at') or '?'}  "
            f"[{session.get('source')}]  {title}"
        )
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    """Show one session.

    Defaults to the classic human inert transcript (operators digging in).
    ``--compact`` prints the same pick-up card the agent tools return.
    ``--json`` dumps structured data (compact card when ``--compact``, else full).
    """
    source = args.source
    cwd = _cwd(args)
    compact = bool(getattr(args, "compact", False))

    try:
        if compact or args.json:
            from . import handlers as handlers_mod

            detail = "compact" if compact else "full"
            payload = handlers_mod._show_for(
                source,
                {
                    "ref": args.ref,
                    "cwd": cwd,
                    "within_min": args.within_min,
                    "max_tool_chars": args.max_tool_chars,
                    "detail": detail,
                },
            )
            if not payload.get("ok", True) and payload.get("ok") is False:
                # handlers wrap errors in the tool decorator only. _show_for raises.
                pass
            if args.json:
                print(json.dumps(payload, indent=2, ensure_ascii=True))
                return 0
            card = payload.get("pickup_card") or ""
            print(card)
            warnings = payload.get("warnings") or []
            if warnings:
                print()
                print("warnings:")
                for item in warnings[:6]:
                    if isinstance(item, dict):
                        print(f"  - {item.get('message') or item}")
                    else:
                        print(f"  - {item}")
            return 0

        candidate = reader_mod.resolve_session(
            source, args.ref, cwd, args.within_min
        )
        result = reader_mod.read_resolved_session(candidate, args.max_tool_chars)
        print(reader_mod.render_human(result), end="")
        return 0
    except reader_mod.AmbiguousReference as exc:
        _say(f"error: {exc}")
        _say("Matches (choose a native id or path):")
        for match in exc.matches:
            _say(
                f"  {match['session_id']}  [{match.get('source')}]  "
                f"{match.get('title') or '(untitled)'}"
            )
        return 2
    except reader_mod.ReaderError as exc:
        _say(f"error: {exc}")
        return 2


def cmd_doctor(args: argparse.Namespace) -> int:
    del args
    ok = True
    _say(f"reader script: {READER_PATH} ({'ok' if READER_PATH.is_file() else 'MISSING'})")
    if not READER_PATH.is_file():
        ok = False

    claude_dir = reader_mod._claude_config_dir()
    projects = claude_dir / "projects"
    _say(f"claude config: {claude_dir} ({'present' if claude_dir.is_dir() else 'missing'})")
    if projects.is_dir():
        try:
            project_count = sum(1 for _ in projects.iterdir())
        except OSError:
            project_count = -1
        _say(f"  projects: {project_count} entries")
    else:
        _say("  projects: missing")

    codex_dir = reader_mod._codex_home()
    _say(f"codex home: {codex_dir} ({'present' if codex_dir.is_dir() else 'missing'})")
    zstd = shutil.which("zstd")
    _say(f"  zstd on PATH: {'yes' if zstd else 'no (needed for .jsonl.zst rollouts)'}")

    _say("cursor: discovery via list probe (CLI + Desktop stores)")

    cwd = os.getcwd()
    for source in SOURCES:
        try:
            sessions = reader_mod.discover_sessions(source, cwd, 0)
            _say(f"  {source} sessions for cwd: {len(sessions)}")
        except Exception as exc:
            _say(f"  {source} list probe failed: {exc}")
            ok = False

    if ok:
        _say("doctor: ok")
        return 0
    _say("doctor: issues found")
    return 1
