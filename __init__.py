"""Resume Claude / Codex / Cursor sessions inside Hermes Agent.

Registration only. Shared reader lives under ``scripts/session_reader.py``.

Hermes loads this as ``hermes_plugins.resume_session`` with ``__path__`` pointed
at the plugin directory, which is why the relative imports work from
``~/.hermes/plugins/resume-session/`` without sys.path surgery.
"""

from __future__ import annotations

import logging
from collections.abc import Callable

from hermes_sdk import Plugin, SetupContext

from . import cli, handlers, schemas
from .runtime import SOURCES
from .sdk_tools import declare
from .skill_install import install_slash_skills

logger = logging.getLogger(__name__)

__version__ = "0.3.2"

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


plugin = Plugin()

for _name, _handler in _HANDLERS.items():
    declare(
        plugin,
        schemas.ALL_SCHEMAS[_name],
        _handler,
        toolset=TOOLSET,
        emoji=schemas.EMOJI.get(_name, "↪️"),
    )

for _name, _description in _PLUGIN_SKILL_DESCRIPTIONS.items():
    plugin.skill(_name, f"skills/{_name}/SKILL.md", _description)

plugin.cli_command(
    "resume-session", "Resume Claude/Codex/Cursor sessions: list, show, doctor"
)(cli.usage)
plugin.cli_command(
    "resume-session list", "List sessions for a cwd", arguments=cli.LIST_ARGUMENTS
)(cli.cmd_list)
plugin.cli_command(
    "resume-session show", "Load one session", arguments=cli.SHOW_ARGUMENTS
)(cli.cmd_show)
plugin.cli_command(
    "resume-session doctor", "Check session data paths and reader health"
)(cli.cmd_doctor)


@plugin.setup
def _setup(ctx: SetupContext) -> None:
    try:
        install_slash_skills(ctx.services.profile_home / "skills", force=True)
    except Exception as exc:
        logger.warning("resume-session: slash skills not installed: %s", exc)

    logger.info(
        "resume-session plugin ready: sources=%s tools=%d",
        ",".join(SOURCES),
        len(_HANDLERS),
    )
