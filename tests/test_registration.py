"""Plugin registration surface matches Hermes expectations."""

from __future__ import annotations

import json
from pathlib import Path

import hermes_plugin_resume_session as plugin
import yaml
from hermes_plugin_resume_session import handlers, schemas
from hermes_sdk.commands import CliCommand, Skill, SlashCommand
from hermes_sdk.testing import FakeServices, TestHost

PLUGIN_DIR = Path(__file__).resolve().parents[1]
SOURCES = ("claude", "codex", "cursor")


def test_manifest():
    data = yaml.safe_load((PLUGIN_DIR / "plugin.yaml").read_text(encoding="utf-8"))
    assert data["name"] == "resume-session"
    for source in SOURCES:
        assert f"resume_{source}_list" in data["provides_tools"]
        assert f"resume_{source}_show" in data["provides_tools"]


def _names(kind):
    return {item.name for item in plugin.plugin.extensions if isinstance(item, kind)}


def test_plugin_wires_tools_and_surfaces(tmp_path):
    (tmp_path / "hermes-home").mkdir()
    with TestHost(plugin.plugin, services=FakeServices(profile_home=tmp_path / "hermes-home")):
        pass

    tools = {tool.name: tool for tool in plugin.plugin.tools}
    assert set(tools) == set(plugin._HANDLERS)
    assert len(tools) == 6
    assert {t.toolset for t in tools.values()} == {"resume-session"}
    for name, tool in tools.items():
        assert tool.emoji == schemas.EMOJI[name]
        assert schemas.ALL_SCHEMAS[name]["name"] == name
        assert tool.schema["description"].strip()
        assert tool.schema["description"] == schemas.ALL_SCHEMAS[name]["description"]
        params = tool.schema["parameters"]
        assert params["type"] == "object"
        assert params == schemas.ALL_SCHEMAS[name]["parameters"]
    for skill_name in ("resume-claude", "resume-codex", "resume-cursor"):
        assert skill_name in _names(Skill)
    assert "resume-session" in _names(CliCommand)
    assert "resume-session" not in _names(SlashCommand)
    assert "resume-claude" not in _names(CliCommand)
    for item in plugin.plugin.extensions:
        if isinstance(item, Skill):
            assert item.resolve(PLUGIN_DIR).is_file()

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


def test_show_without_a_session_is_a_reader_error(tmp_path):
    payload = json.loads(handlers.resume_claude_show({"cwd": str(tmp_path)}))
    assert payload.get("ok") is False
    assert payload.get("error_kind") == "reader"


def test_show_default_is_compact_without_turns(claude_project):
    payload = json.loads(handlers.resume_claude_show({"cwd": claude_project}))
    assert payload.get("ok") is True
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


def test_show_full_includes_turns_when_session_exists(claude_project):
    full = json.loads(
        handlers.resume_claude_show({"cwd": claude_project, "detail": "full"})
    )
    assert full.get("ok") is True
    assert full.get("detail") == "full"
    assert isinstance(full.get("turns"), list)
    assert len(full["turns"]) == 4
    assert "detail" in schemas.ALL_SCHEMAS["resume_claude_show"]["parameters"]["properties"]


def test_tool_calls_through_the_sdk(claude_project):
    with TestHost(plugin.plugin) as host:
        listed = json.loads(host.call_tool("resume_claude_list", {"cwd": claude_project}))
        assert [row["title"] for row in listed["sessions"]] == [
            "Fix the auth middleware in ./src/auth.py"
        ]
        # Numbers sent as text and an unset optional value keep working.
        shown = json.loads(
            host.call_tool(
                "resume_claude_show",
                {"cwd": claude_project, "within_min": "", "max_tool_chars": "5", "detail": "full"},
            )
        )
        assert shown["turns"][2]["tool_results"][0]["content"] == "old o..."


def test_terminal_commands(claude_project, tmp_path):
    def run(name, *args):
        host.echoed.clear()
        result = host.run_command(name, list(args))
        return result.status, "\n".join([*host.echoed, result.text]).strip()

    with TestHost(plugin.plugin) as host:
        assert run("resume-session")[0] == 2
        assert run("resume-session")[1].endswith("hermes resume-session doctor")

        status, text = run("resume-session list", "claude", "--cwd", claude_project)
        assert status == 0
        assert "bda9f593-0000-4000-8000-000000000001" in text and "[claude-code]" in text
        status, text = run("resume-session list", "codex", "--cwd", claude_project)
        assert (status, text) == (0, f"No codex sessions found for {claude_project}")

        status, text = run("resume-session show", "claude", "--cwd", claude_project)
        assert status == 0 and "Fixed [/auth], tests pass." in text
        status, text = run("resume-session show", "claude", "--cwd", claude_project, "--compact")
        assert status == 0 and text.startswith("**Resume**")
        status, text = run("resume-session show", "claude", "auth", "--cwd", claude_project, "--json")
        assert status == 0 and json.loads(text)["detail"] == "full"
        status, text = run("resume-session show", "claude", "zzz", "--cwd", claude_project)
        assert status == 2 and text.startswith("error: ")

        status, text = run("resume-session doctor")
        assert status == 0 and text.endswith("doctor: ok")
