"""Load the plugin directory as a real package for unit tests."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

PLUGIN_DIR = Path(__file__).resolve().parents[1]
PKG = "hermes_plugin_resume_session"


def _load_package() -> None:
    if PKG in sys.modules and hasattr(sys.modules[PKG], "plugin"):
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


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    """An empty home, so that no test reads the sessions of whoever runs it."""
    home = tmp_path / "home"
    home.mkdir()
    for name in ("HOME", "USERPROFILE", "APPDATA"):
        monkeypatch.setenv(name, str(home))
    for name in ("CLAUDE_CONFIG_DIR", "CODEX_HOME"):
        monkeypatch.delenv(name, raising=False)
    return home


@pytest.fixture
def claude_project(home, tmp_path):
    """A project folder with one Claude Code session."""
    cwd = str(tmp_path / "project")

    def record(kind, number, content):
        return {
            "type": kind,
            "uuid": f"m{number}",
            "parentUuid": f"m{number - 1}" if number > 1 else None,
            "cwd": cwd,
            "gitBranch": "feature/auth",
            "timestamp": f"2026-05-01T10:0{number}:00Z",
            "message": {"role": kind, "content": content},
        }

    call = {"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": "cat src/auth.py"}}
    result = {"type": "tool_result", "tool_use_id": "t1", "content": "old output"}
    records = [
        record("user", 1, "Fix the auth middleware in ./src/auth.py"),
        record("assistant", 2, [{"type": "text", "text": "Reading it."}, call]),
        record("user", 3, [result]),
        record("assistant", 4, [{"type": "text", "text": "Fixed [/auth], tests pass."}]),
    ]
    folder = home / ".claude" / "projects" / "project"
    folder.mkdir(parents=True)
    (folder / "bda9f593-0000-4000-8000-000000000001.jsonl").write_text(
        "".join(json.dumps(item) + "\n" for item in records), encoding="utf-8"
    )
    return cwd
