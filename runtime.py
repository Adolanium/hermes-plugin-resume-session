"""Handler plumbing: always JSON strings, never raise out of tools."""

from __future__ import annotations

import functools
import json
import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

PLUGIN_DIR = Path(__file__).resolve().parent
READER_PATH = PLUGIN_DIR / "scripts" / "session_reader.py"
SOURCES = ("claude", "codex", "cursor")


def tool(fn: Callable[..., dict[str, Any]]) -> Callable[..., str]:
    @functools.wraps(fn)
    def wrapper(args: dict[str, Any], **kwargs: Any) -> str:
        args = args if isinstance(args, dict) else {}
        try:
            result = fn(args, **kwargs)
        except Exception as exc:
            from . import reader as reader_mod

            if isinstance(exc, reader_mod.AmbiguousReference):
                result = {
                    "ok": False,
                    "error": str(exc),
                    "error_kind": "ambiguous",
                    "error_code": "AMBIGUOUS_REFERENCE",
                    "matches": exc.matches,
                    "next_step": (
                        "Do not guess. Show the candidate list and ask the user "
                        "to pick a native session id or path."
                    ),
                    "inert": True,
                }
            elif isinstance(exc, reader_mod.ReaderError):
                result = {
                    "ok": False,
                    "error": str(exc),
                    "error_kind": "reader",
                    "error_code": "READER_ERROR",
                    "next_step": (
                        "Check the source's data dir (Claude ~/.claude, Codex "
                        "~/.codex, Cursor local store), confirm the cwd, or try "
                        "the matching list tool first."
                    ),
                    "inert": True,
                }
            else:
                logger.exception("resume-session tool %s failed", fn.__name__)
                result = {
                    "ok": False,
                    "error": f"{type(exc).__name__}: {exc}",
                    "error_kind": "internal",
                    "error_code": "INTERNAL",
                    "next_step": (
                        "Bug in hermes-plugin-resume-session. Report it and "
                        "continue without this session load."
                    ),
                    "inert": True,
                }
        try:
            return json.dumps(result, default=str, ensure_ascii=False)
        except Exception:
            return json.dumps({"ok": False, "error": "Result was not serializable."})

    return wrapper
