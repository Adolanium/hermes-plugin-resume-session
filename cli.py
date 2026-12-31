"""``hermes resume-session ...`` terminal surface (claude / codex / cursor)."""

from __future__ import annotations

import json
import os
import shutil
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from hermes_sdk import CliArgument, CliContext, CliResult

from . import reader as reader_mod
from .runtime import READER_PATH, SOURCES

LIST_ARGUMENTS = (
    CliArgument("source", choices=SOURCES, help="claude | codex | cursor"),
    CliArgument("--cwd", help="Working directory (default: process cwd)"),
    CliArgument("--within-min", kind=int, default=0, help="Only sessions within N minutes"),
    CliArgument("--json", flag=True, help="Print structured JSON"),
)

SHOW_ARGUMENTS = (
    CliArgument("source", choices=SOURCES, help="claude | codex | cursor"),
    CliArgument(
        "ref",
        optional=True,
        default="latest",
        help="Session id, path, free text, or 'latest' (default)",
    ),
    CliArgument("--cwd", help="Working directory (default: process cwd)"),
    CliArgument("--within-min", kind=int, default=0, help="Only sessions within N minutes"),
    CliArgument("--max-tool-chars", kind=int, default=300),
    CliArgument(
        "--compact",
        flag=True,
        help="Print the pick-up card only (same shape as the agent tool default)",
    ),
    CliArgument("--json", flag=True, help="Print structured JSON"),
)


def usage(ctx: CliContext, args: Mapping[str, Any]) -> CliResult:
    del ctx, args
    return CliResult(
        "usage: hermes resume-session list|show <claude|codex|cursor> [ref]\n"
        "       hermes resume-session doctor",
        2,
    )


def _cwd(args: Mapping[str, Any]) -> str:
    raw = args["cwd"]
    if isinstance(raw, str) and raw.strip():
        return str(Path(raw).expanduser())
    return os.getcwd()


def cmd_list(ctx: CliContext, args: Mapping[str, Any]) -> CliResult:
    source = args["source"]
    cwd = _cwd(args)
    try:
        sessions = reader_mod.discover_sessions(source, cwd, args["within_min"])
    except reader_mod.ReaderError as exc:
        ctx.echo(f"error: {exc}")
        return CliResult(status=2)
    if args["json"]:
        ctx.echo(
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
        return CliResult()
    if not sessions:
        ctx.echo(f"No {source} sessions found for {cwd}")
        return CliResult()
    ctx.echo(f"{source} sessions for {cwd}:")
    for session in sessions:
        title = session.get("title") or "(untitled)"
        ctx.echo(
            f"  {session['session_id']}  {session.get('updated_at') or '?'}  "
            f"[{session.get('source')}]  {title}"
        )
    return CliResult()


def cmd_show(ctx: CliContext, args: Mapping[str, Any]) -> CliResult:
    """Show one session.

    Defaults to the classic human inert transcript (operators digging in).
    ``--compact`` prints the same pick-up card the agent tools return.
    ``--json`` dumps structured data (compact card when ``--compact``, else full).
    """
    source = args["source"]
    cwd = _cwd(args)
    compact = args["compact"]

    try:
        if compact or args["json"]:
            from . import handlers as handlers_mod

            detail = "compact" if compact else "full"
            payload = handlers_mod._show_for(
                source,
                {
                    "ref": args["ref"],
                    "cwd": cwd,
                    "within_min": args["within_min"],
                    "max_tool_chars": args["max_tool_chars"],
                    "detail": detail,
                },
            )
            if not payload.get("ok", True) and payload.get("ok") is False:
                # handlers wrap errors in the tool decorator only. _show_for raises.
                pass
            if args["json"]:
                ctx.echo(json.dumps(payload, indent=2, ensure_ascii=True))
                return CliResult()
            card = payload.get("pickup_card") or ""
            ctx.echo(card)
            warnings = payload.get("warnings") or []
            if warnings:
                ctx.echo("")
                ctx.echo("warnings:")
                for item in warnings[:6]:
                    if isinstance(item, dict):
                        ctx.echo(f"  - {item.get('message') or item}")
                    else:
                        ctx.echo(f"  - {item}")
            return CliResult()

        candidate = reader_mod.resolve_session(
            source, args["ref"], cwd, args["within_min"]
        )
        result = reader_mod.read_resolved_session(candidate, args["max_tool_chars"])
        ctx.echo(reader_mod.render_human(result).removesuffix("\n"))
        return CliResult()
    except reader_mod.AmbiguousReference as exc:
        ctx.echo(f"error: {exc}")
        ctx.echo("Matches (choose a native id or path):")
        for match in exc.matches:
            ctx.echo(
                f"  {match['session_id']}  [{match.get('source')}]  "
                f"{match.get('title') or '(untitled)'}"
            )
        return CliResult(status=2)
    except reader_mod.ReaderError as exc:
        ctx.echo(f"error: {exc}")
        return CliResult(status=2)


def cmd_doctor(ctx: CliContext, args: Mapping[str, Any]) -> CliResult:
    del args
    ok = True
    ctx.echo(f"reader script: {READER_PATH} ({'ok' if READER_PATH.is_file() else 'MISSING'})")
    if not READER_PATH.is_file():
        ok = False

    claude_dir = reader_mod._claude_config_dir()
    projects = claude_dir / "projects"
    ctx.echo(f"claude config: {claude_dir} ({'present' if claude_dir.is_dir() else 'missing'})")
    if projects.is_dir():
        try:
            project_count = sum(1 for _ in projects.iterdir())
        except OSError:
            project_count = -1
        ctx.echo(f"  projects: {project_count} entries")
    else:
        ctx.echo("  projects: missing")

    codex_dir = reader_mod._codex_home()
    ctx.echo(f"codex home: {codex_dir} ({'present' if codex_dir.is_dir() else 'missing'})")
    zstd = shutil.which("zstd")
    ctx.echo(f"  zstd on PATH: {'yes' if zstd else 'no (needed for .jsonl.zst rollouts)'}")

    ctx.echo("cursor: discovery via list probe (CLI + Desktop stores)")

    cwd = os.getcwd()
    for source in SOURCES:
        try:
            sessions = reader_mod.discover_sessions(source, cwd, 0)
            ctx.echo(f"  {source} sessions for cwd: {len(sessions)}")
        except Exception as exc:
            ctx.echo(f"  {source} list probe failed: {exc}")
            ok = False

    if ok:
        ctx.echo("doctor: ok")
        return CliResult()
    ctx.echo("doctor: issues found")
    return CliResult(status=1)
