"""Resume Claude / Codex / Cursor sessions inside Hermes Agent.

Registration only. Shared reader lives under ``scripts/session_reader.py``.

Hermes loads this as ``hermes_plugins.resume_session`` with ``__path__`` pointed
at the plugin directory, which is why the relative imports work from
``~/.hermes/plugins/resume-session/`` without sys.path surgery.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

from . import handlers, schemas
from .runtime import SOURCES

logger = logging.getLogger(__name__)

__version__ = "0.3.1"

TOOLSET = "resume-session"

_HANDLERS: dict[str, Callable[..., str]] = {
    "resume_claude_list": handlers.resume_claude_list,
    "resume_claude_show": handlers.resume_claude_show,
    "resume_codex_list": handlers.resume_codex_list,
    "resume_codex_show": handlers.resume_codex_show,
    "resume_cursor_list": handlers.resume_cursor_list,
    "resume_cursor_show": handlers.resume_cursor_show,
}

_PLUGIN_SKILL_DESCRIPTIONS = {
    "resume-claude": "Resume work from a recent Claude Code session.",
    "resume-codex": "Resume work from a recent Codex session.",
    "resume-cursor": "Resume work from a recent Cursor session.",
}


def _register_plugin_skills(ctx: Any) -> None:
    skills_dir = Path(__file__).parent / "skills"
    if not skills_dir.is_dir():
        return
    for child in sorted(skills_dir.iterdir()):
        skill_file = child / "SKILL.md"
        if not skill_file.exists():
            continue
        try:
            ctx.register_skill(
                child.name,
                skill_file,
                description=_PLUGIN_SKILL_DESCRIPTIONS.get(child.name, ""),
            )
        except Exception as exc:
            logger.warning("resume-session: skill %s not registered: %s", child.name, exc)


def register(ctx: Any) -> None:
    for name, handler in _HANDLERS.items():
        ctx.register_tool(
            name=name,
            toolset=TOOLSET,
            schema=schemas.ALL_SCHEMAS[name],
            handler=handler,
            emoji=schemas.EMOJI.get(name, "↪️"),
        )

    _register_plugin_skills(ctx)

    try:
        from .skill_install import install_slash_skills

        install_slash_skills(force=True)
    except Exception as exc:
        logger.warning("resume-session: slash skills not installed: %s", exc)

    try:
        from .cli import build_parser, run_command

        ctx.register_cli_command(
            name="resume-session",
            help="Resume Claude/Codex/Cursor sessions: list, show, doctor",
            setup_fn=build_parser,
            handler_fn=run_command,
            description=(
                "List and load foreign coding-agent sessions as untrusted inert "
                "history. Sources: claude, codex, cursor. "
                "Start with 'hermes resume-session doctor'."
            ),
        )
    except Exception as exc:
        logger.warning("resume-session: CLI not registered: %s", exc)

    logger.info(
        "resume-session plugin ready: sources=%s tools=%d",
        ",".join(SOURCES),
        len(_HANDLERS),
    )
