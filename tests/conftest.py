"""Load the plugin directory as a real package for unit tests."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

PLUGIN_DIR = Path(__file__).resolve().parents[1]
PKG = "hermes_plugin_resume_session"


def _load_package() -> None:
    if PKG in sys.modules and hasattr(sys.modules[PKG], "register"):
        return
    init_path = PLUGIN_DIR / "__init__.py"
    spec = importlib.util.spec_from_file_location(
        PKG,
        init_path,
        submodule_search_locations=[str(PLUGIN_DIR)],
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    module.__path__ = [str(PLUGIN_DIR)]  # type: ignore[attr-defined]
    sys.modules[PKG] = module
    spec.loader.exec_module(module)


_load_package()
