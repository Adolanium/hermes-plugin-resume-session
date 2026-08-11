"""CLI entry of the bundled session_reader still works for all sources."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

READER = Path(__file__).resolve().parents[1] / "scripts" / "session_reader.py"


def _list(source: str) -> dict:
    completed = subprocess.run(
        [
            sys.executable,
            str(READER),
            source,
            "list",
            "--cwd",
            str(READER.parent),
            "--json",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    return json.loads(completed.stdout)


def test_reader_list_json_claude():
    data = _list("claude")
    assert data["tool"] == "claude"
    assert "sessions" in data


def test_reader_list_json_codex():
    data = _list("codex")
    assert data["tool"] == "codex"
    assert "sessions" in data


def test_reader_list_json_cursor():
    data = _list("cursor")
    assert data["tool"] == "cursor"
    assert "sessions" in data
