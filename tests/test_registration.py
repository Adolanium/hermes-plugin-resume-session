"""Plugin registration surface matches Hermes expectations."""

from __future__ import annotations

import json
from pathlib import Path

import hermes_plugin_resume_session as plugin
import yaml
from hermes_plugin_resume_session import handlers, schemas

PLUGIN_DIR = Path(__file__).resolve().parents[1]
SOURCES = ("claude", "codex", "cursor")


class FakeContext:
    def __init__(self):
        self.tools = {}
        self.hooks = {}
        self.skills = {}
        self.cli_commands = {}
        self.commands = {}

    def register_tool(self, name, toolset, schema, handler, check_fn=None, emoji="", **kw):
        assert name not in self.tools
        self.tools[name] = {
            "toolset": toolset,
            "schema": schema,
            "handler": handler,
            "check_fn": check_fn,
            "emoji": emoji,
        }

    def register_hook(self, hook_name, callback):
        self.hooks.setdefault(hook_name, []).append(callback)

    def register_skill(self, name, path, description=""):
        assert Path(path).exists()
        self.skills[name] = {"path": path, "description": description}

    def register_cli_command(self, name, help, setup_fn, handler_fn=None, description=""):
        self.cli_commands[name] = {"setup_fn": setup_fn, "handler_fn": handler_fn}

    def register_command(self, name, handler, description="", args_hint=""):
        self.commands[name] = {"handler": handler, "args_hint": args_hint}


def test_manifest():
    data = yaml.safe_load((PLUGIN_DIR / "plugin.yaml").read_text(encoding="utf-8"))
    assert data["name"] == "resume-session"
    for source in SOURCES:
        assert f"resume_{source}_list" in data["provides_tools"]
        assert f"resume_{source}_show" in data["provides_tools"]


def test_register_wires_tools_and_surfaces(tmp_path, monkeypatch):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path / "hermes-home"))
    (tmp_path / "hermes-home").mkdir()

    ctx = FakeContext()
    plugin.register(ctx)
    assert set(ctx.tools) == set(plugin._HANDLERS)
    assert len(ctx.tools) == 6
    assert {t["toolset"] for t in ctx.tools.values()} == {"resume-session"}
    for name, entry in ctx.tools.items():
        assert entry["schema"]["name"] == name
        assert entry["schema"]["description"].strip()
        params = entry["schema"]["parameters"]
        assert params["type"] == "object"
    for skill_name in ("resume-claude", "resume-codex", "resume-cursor"):
        assert skill_name in ctx.skills
    assert "resume-session" in ctx.cli_commands
    assert "resume-session" not in ctx.commands
    assert "resume-claude" not in ctx.cli_commands

    for skill_name in ("resume-claude", "resume-codex", "resume-cursor"):
        skill_dest = tmp_path / "hermes-home" / "skills" / skill_name / "SKILL.md"
        assert skill_dest.is_file()
        script_dest = (
            tmp_path
            / "hermes-home"
            / "skills"
            / skill_name
            / "scripts"
            / "session_reader.py"
        )
        assert script_dest.is_file()


def test_schema_keys_match_handlers():
    assert set(schemas.ALL_SCHEMAS) == set(plugin._HANDLERS)


def test_slash_skill_packages_exist():
    for skill_name in ("resume-claude", "resume-codex", "resume-cursor"):
        skill = PLUGIN_DIR / "skills" / skill_name / "SKILL.md"
        assert skill.is_file(), skill
        text = skill.read_text(encoding="utf-8")
        assert text.lstrip().startswith("---")
        assert "pickup" in text.lower() or "**Resume**" in text
        assert "12 lines" in text or "pickup_card" in text
        assert "silent until Disk" in text.lower() or "Quiet verify" in text
        assert "own line" in text.lower()
    reader = PLUGIN_DIR / "scripts" / "session_reader.py"
    assert reader.is_file()


def _frontmatter_description(skill_md: Path) -> str:
    text = skill_md.read_text(encoding="utf-8").lstrip("\ufeff")
    assert text.startswith("---"), skill_md
    end = text.find("\n---", 3)
    assert end != -1, skill_md
    block = text[3:end]
    for line in block.splitlines():
        if line.startswith("description:"):
            value = line[len("description:") :].strip().strip("'\"")
            assert value and not value.startswith(">")
            return value
    raise AssertionError(f"no description in {skill_md}")


def test_skill_descriptions_fit_hermes_60_char_budget():
    # Hermes skill index truncates past SKILL_PROMPT_DESC_LIMIT (60).
    for skill_name in ("resume-claude", "resume-codex", "resume-cursor"):
        desc = _frontmatter_description(
            PLUGIN_DIR / "skills" / skill_name / "SKILL.md"
        )
        assert len(desc) <= 60, f"{skill_name}: {len(desc)} chars: {desc!r}"
        assert desc.endswith("."), f"{skill_name}: must end with a period"
    for name, desc in plugin._PLUGIN_SKILL_DESCRIPTIONS.items():
        assert len(desc) <= 60, f"register desc {name}: {len(desc)}"
        assert desc.endswith(".")


def test_list_handlers_return_json():
    for source, fn in (
        ("claude", handlers.resume_claude_list),
        ("codex", handlers.resume_codex_list),
        ("cursor", handlers.resume_cursor_list),
    ):
        payload = json.loads(fn({"cwd": str(PLUGIN_DIR)}))
        assert "ok" in payload
        assert payload.get("inert") is True
        assert payload.get("tool") == source


def test_show_default_is_compact_without_turns():
    # Real Claude data under hermes-agent cwd if present; else empty-session error is ok.
    cwd = r"C:\Developer\Hermes\hermes-agent"
    payload = json.loads(handlers.resume_claude_show({"cwd": cwd}))
    if not payload.get("ok"):
        # No session for that cwd in this environment.
        assert payload.get("error_kind") in {"reader", "ambiguous"}
        return
    assert payload.get("detail") == "compact"
    assert "turns" not in payload
    assert payload.get("pickup_card")
    card = payload["pickup_card"]
    assert "**Resume**" in card
    assert "last_user_request" in payload
    # Each major label must be on its own line (not one dense paragraph).
    for label in ("**Resume**", "**Goal**", "**Stop**", "**Disk**", "**Next**"):
        assert f"\n{label}" in f"\n{card}", f"missing line break before {label}"
    assert "SILENT until Disk" in payload.get("note", "")


def test_show_full_includes_turns_when_session_exists():
    cwd = r"C:\Developer\Hermes\hermes-agent"
    compact = json.loads(handlers.resume_claude_show({"cwd": cwd}))
    if not compact.get("ok"):
        return
    full = json.loads(
        handlers.resume_claude_show({"cwd": cwd, "detail": "full"})
    )
    assert full.get("ok") is True
    assert full.get("detail") == "full"
    assert isinstance(full.get("turns"), list)
    assert "detail" in schemas.ALL_SCHEMAS["resume_claude_show"]["parameters"]["properties"]
