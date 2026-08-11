"""Install /resume-claude, /resume-codex, /resume-cursor as user skills.

Plugin slash commands paint as muted system lines in desktop. Real skills under
``$HERMES_HOME/skills/`` become normal agent turns with tools + assistant reply.

Each skill gets a copy of ``scripts/session_reader.py`` for terminal fallback.
"""

from __future__ import annotations

import logging
import shutil
from pathlib import Path

logger = logging.getLogger(__name__)

SKILL_NAMES = ("resume-claude", "resume-codex", "resume-cursor")


def _plugin_dir() -> Path:
    return Path(__file__).resolve().parent


def _source_skill_dir(name: str) -> Path:
    return _plugin_dir() / "skills" / name


def _reader_src() -> Path:
    return _plugin_dir() / "scripts" / "session_reader.py"


def hermes_skills_root() -> Path | None:
    try:
        from hermes_constants import get_hermes_home

        return Path(get_hermes_home()) / "skills"
    except Exception:
        pass
    import os

    env_home = os.environ.get("HERMES_HOME", "").strip()
    if env_home:
        return Path(env_home).expanduser() / "skills"
    home = Path.home() / ".hermes" / "skills"
    return home if home.parent.is_dir() else None


def install_slash_skills(*, force: bool = True) -> list[Path]:
    """Copy all packaged resume skills into Hermes' user skills dir."""
    root = hermes_skills_root()
    if root is None:
        logger.warning("resume-session: could not resolve Hermes skills directory")
        return []

    reader = _reader_src()
    if not reader.is_file():
        logger.warning("resume-session: session_reader missing at %s", reader)
        return []

    installed: list[Path] = []
    for name in SKILL_NAMES:
        dest = _install_one(root, name, reader, force=force)
        if dest is not None:
            installed.append(dest)

    if installed:
        _reload_skill_commands()
    return installed


def install_slash_skill(*, force: bool = True) -> Path | None:
    """Back-compat alias: install all skills, return resume-claude dest if any."""
    installed = install_slash_skills(force=force)
    for path in installed:
        if path.name == "resume-claude":
            return path
    return installed[0] if installed else None


def _install_one(
    root: Path, name: str, reader: Path, *, force: bool
) -> Path | None:
    src = _source_skill_dir(name)
    skill_md = src / "SKILL.md"
    if not skill_md.is_file():
        logger.warning("resume-session: packaged skill missing at %s", skill_md)
        return None

    dest = root / name
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / "SKILL.md"
    new_text = skill_md.read_text(encoding="utf-8")
    scripts_dest = dest / "scripts"
    scripts_dest.mkdir(parents=True, exist_ok=True)
    reader_dest = scripts_dest / "session_reader.py"

    if target.is_file() and reader_dest.is_file() and not force:
        old = target.read_text(encoding="utf-8")
        if old == new_text and reader_dest.read_bytes() == reader.read_bytes():
            return dest

    target.write_text(new_text, encoding="utf-8")
    shutil.copy2(reader, reader_dest)

    for path in src.iterdir():
        if path.name in {"SKILL.md", "scripts"} or path.name.startswith("."):
            continue
        if path.is_file():
            shutil.copy2(path, dest / path.name)

    logger.info("resume-session: installed slash skill at %s", dest)
    return dest


def _reload_skill_commands() -> None:
    try:
        from agent.skill_commands import reload_skills

        reload_skills()
    except Exception:
        logger.debug("resume-session: skill reload skipped", exc_info=True)
