"""Import the bundled session_reader without packaging it as a subpackage.

The reader lives under ``scripts/`` so every skill can share one copy and the
CLI/tools import the same module.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

_READER_PATH = Path(__file__).resolve().parent / "scripts" / "session_reader.py"
_MODULE_NAME = "hermes_plugins_resume_session_reader"


def _load() -> ModuleType:
    existing = sys.modules.get(_MODULE_NAME)
    if existing is not None:
        return existing
    if not _READER_PATH.is_file():
        raise FileNotFoundError(f"session_reader missing at {_READER_PATH}")
    spec = importlib.util.spec_from_file_location(_MODULE_NAME, _READER_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"could not load session_reader from {_READER_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[_MODULE_NAME] = module
    spec.loader.exec_module(module)
    return module


_mod = _load()

TOOLS = _mod.TOOLS
ReaderError = _mod.ReaderError
AmbiguousReference = _mod.AmbiguousReference
discover_sessions = _mod.discover_sessions
resolve_session = _mod.resolve_session
read_resolved_session = _mod.read_resolved_session
render_human = _mod.render_human
main = _mod.main
_claude_config_dir = _mod._claude_config_dir
_codex_home = _mod._codex_home
