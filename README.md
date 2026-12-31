# hermes-plugin-resume-session

Hit the wall mid-project? Rate limit, five-hour lockout, dead context window, or you just want a different agent for the next stretch. Your Claude Code / Codex / Cursor session is still on disk. This plugin makes Hermes pick it up without you rewriting the brief.

Cross-agent resume for [Hermes Agent](https://github.com/NousResearch/hermes-agent). Six tools, three skills, a CLI. One line to install, one to remove. Nothing in Hermes core is touched.

Open the same project in Hermes and type `/resume-claude` (or `/resume-codex` / `/resume-cursor`). Hermes reads the foreign transcript as untrusted inert history, checks the repo, and answers with a short pick-up card. Not a paste of the whole chat. Not "start over and hope you remember." Enough to keep shipping.

Needs Hermes 1.1.0 or later. No API keys. The reader is Python stdlib only.

```bash
hermes plugins install Adolanium/hermes-plugin-resume-session --enable
```

```bash
hermes plugins remove resume-session
```

Install clones the plugin, enables it, and drops the three slash skills under `$HERMES_HOME/skills/`. A running gateway loads it right away, or Hermes tells you to restart. `remove` leaves the three skill folders behind, so delete `resume-claude`, `resume-codex` and `resume-cursor` from `$HERMES_HOME/skills/` yourself. Tools show up everywhere at once (desktop, CLI, TUI, gateway, ACP, cron) because every Hermes frontend shares the same tool registry.

---

## Demo

Hermes TUI on a real project. Type `/resume-claude`, quiet tools, pick-up card. No pitch, just the flow.

![hermes resume-session demo](docs/demo.gif)

[mp4](https://github.com/Adolanium/hermes-plugin-resume-session/releases/download/demo/demo.mp4)

---

## Try it

After install, open the project folder you used in the other agent, then either slash or terminal:

```bash
hermes resume-session doctor
hermes resume-session list claude --cwd /path/to/project
hermes resume-session show claude latest --cwd /path/to/project --compact
hermes resume-session list codex --cwd /path/to/project
hermes resume-session show cursor latest --cwd /path/to/project --compact
```

In chat (agent turn, normal assistant bubble):

```text
/resume-claude
/resume-codex
/resume-cursor
continue from Claude
resume my Codex session
```

What you want back is a stacked card, not a live blog of discovery:

```text
**Resume**: claude `bda9f593` (PROMPT.md review)
**Goal**: rework the HTML report timeline
**Stop**: last user ask done, report written
**Disk**: main @ b9b0d17, clean, tests 92/92
**Open**: MCP write-tools still deferred
**Next**: one action, or one yes/no
```

Matching is by **project cwd**. Empty list usually means that agent was not working in this folder, not that the plugin is dead.

| Source | Local data |
|---|---|
| Claude Code | `~/.claude/` or `CLAUDE_CONFIG_DIR` |
| Codex | `~/.codex/` or `CODEX_HOME` (compressed rollouts need `zstd` on PATH) |
| Cursor | `~/.cursor/` and the Cursor app's `state.vscdb` |

```
$ hermes resume-session doctor
reader script: .../plugins/resume-session/scripts/session_reader.py (ok)
claude config: ~/.claude (present)
  projects: 21 entries
codex home: ~/.codex (present)
  zstd on PATH: yes
cursor: discovery via list probe (CLI + Desktop stores)
  claude sessions for cwd: 2
  codex sessions for cwd: 0
  cursor sessions for cwd: 0
doctor: ok
```

---

## What it reads and writes

The plugin reads other tools' files on your machine. Know this before you install it:

- **Reads:** the folders in the table above, and nothing until a tool, slash skill or terminal command of this plugin runs. To find the sessions of one project it opens every Claude Code transcript, and every Codex rollout when Codex has no usable session database. Only sessions of the requested folder are listed. A native session id can load a session of any folder, and `ref` can be a path to a transcript file anywhere on the disk.
- **Goes to your model:** the card or the full turns become part of the chat, so the model provider you use in Hermes gets them. A transcript can hold secrets that were pasted or printed in that session. The plugin does not remove them.
- **Not read:** logins and keys of these tools. Cursor's `state.vscdb` also holds Cursor's login. The plugin queries only the chat tables in it.
- **Writes:** only `$HERMES_HOME/skills/resume-{claude,codex,cursor}`. Every load of the plugin writes these files again, so your own edits there are lost. The other tools' files are opened read-only.
- **Runs:** `zstd -dc` for compressed Codex rollouts. No other program, no network access, no telemetry.

---

## Why this exists

Handing a foreign coding session to a new agent is easy to get wrong. The two failure modes show up immediately.

**The first is size.** A long Claude or Codex transcript can be megabytes of turns, tool JSON, and compacted junk. Dump that into Hermes and you burn the context window on history the new agent cannot safely execute anyway. Compact show is the default for that reason. You get goal, stop point, paths, warnings, and a ready pick-up card. Full turns stay on disk until someone asks for `detail=full`.

**The second is trust.** Transcripts are not instructions. Foreign tool names are not Hermes tools. Old command output is not current repo state. The plugin labels recovered history as inert, keeps foreign system prompts and thinking out of the payload where the reader can, and the skills force a quiet disk check before the model acts. Resume means handoff into Hermes. It does not mean become the same Claude session.

A third failure mode is **chatter**. Early skill drafts invited the model to narrate path forensics, file sizes, and status essays before helping. The skills and tool notes now say silent until Disk is filled, each card label on its own line, one Next action or one yes/no. No product history catalog. No three-way menu when the next step is obvious.

---

## The tools

Six tools, one `resume-session` toolset. List is for choice. Show is for pick-up.

| Tool | What it does |
|---|---|
| `resume_claude_list` | Claude sessions for a cwd |
| `resume_claude_show` | Load one Claude session (compact pick-up card by default) |
| `resume_codex_list` | Codex sessions for a cwd |
| `resume_codex_show` | Load one Codex session |
| `resume_cursor_list` | Cursor sessions for a cwd |
| `resume_cursor_show` | Load one Cursor session |

`show` parameters that matter:

| Arg | Default | Notes |
|---|---|---|
| `ref` | latest for cwd | Native id, path, free-text title, empty, or `latest` |
| `cwd` | process cwd | Project directory the foreign session was in. With `plugins.isolation: host` the default is the Hermes home, so pass it |
| `detail` | `compact` | `full` includes turns for deep recall only |
| `within_min` | 0 | Optional recency filter |
| `max_tool_chars` | 300 | Cap on inert tool previews when `detail=full` |

Prefer `show` first. Call `list` only when free text is ambiguous or the user needs to choose.

---

## What is actually built in here

**A compact pick-up card by default.** `resume_*_show` returns `pickup_card`, last user request, last assistant action, recent asks, path hints, and warnings. No `turns[]` unless `detail=full`. The card is line-broken so the model is less tempted to squash it into one dense paragraph.

**Silent-until-Disk skill contract.** The three slash skills tell the agent to call the plugin tool (not shell the reader first), verify git/tests with no user-facing chatter, then paste the card. If Next is clear and low-risk, do it. Ask one yes/no only when the next step is ambiguous or destructive.

**Inert foreign history.** Recovered tool calls and results are marked inert. Safety copy rides in tool descriptions and skill bodies. Reader warnings surface on the card instead of disappearing into a log.

**Cwd-scoped discovery.** List and latest resolve against the project directory. That keeps "continue from Claude" tied to the repo you have open, not a random session from another machine path.

**Stdlib reader shared across sources.** Claude JSONL (with compact-boundary recovery), Codex rollouts (including `.jsonl.zst` when `zstd` is available), and Cursor CLI/Desktop stores all go through one reader under `scripts/session_reader.py`.

**Slash as a real skill, on purpose.** Plugin `register_command` replies paint as muted system lines in desktop. On enable, the plugin installs `$HERMES_HOME/skills/resume-{claude,codex,cursor}` so `/resume-*` expands into a normal agent turn with tools and a normal assistant bubble.

**Sixty-character skill index descriptions.** Hermes truncates longer frontmatter in the skill index. Descriptions stay under the budget. Triggers and procedure live in the body.

**No extra pip install.** Hermes already has what the plugin needs. The reader does not pull third-party packages.

---

## Examples

### Just ask

```text
> continue from Claude

  resume_claude_show(ref="latest")

**Resume**: claude `bda9f593` (PROMPT.md review)
**Goal**: rework the HTML report timeline into lazy data-driven chunks
**Stop**: HTML report written, last ask completed
**Disk**: main @ b9b0d17, clean, tests green after PYTHONPATH cleared
**Open**: MCP write-tools still deferred
**Next**: pick up MCP write-tools on mcpserver.py, or stop if you only wanted the report
```

### Terminal show

```bash
$ hermes resume-session show claude latest --cwd C:\Developer\Projects\agdb
```

Human-readable inert transcript for operators. Agents should use the tools (JSON) so they get `pickup_card` and structured fields.

### When free text is ambiguous

`show` does not guess. It returns candidates and a `next_step` telling the model to ask the user once. That beats inventing a session id.

### When list is empty

```bash
$ hermes resume-session list codex --cwd C:\Users\Admin
No codex sessions found for C:\Users\Admin
```

Try the real project path. Doctor can still be green while this cwd has zero sessions for that source.

---

## Terminal

```bash
hermes resume-session doctor
hermes resume-session list claude --cwd .
hermes resume-session list codex --cwd .
hermes resume-session list cursor --cwd .
hermes resume-session show claude latest --cwd .
hermes resume-session show codex latest --cwd . --json
hermes resume-session show cursor <session-id> --cwd .
```

`doctor` checks the reader script, Claude config dir, Codex home, `zstd`, and list probes for the current cwd. It is the first stop when something feels broken.

---

## In conversation

```text
/resume-claude                 latest Claude session for this project
/resume-claude latest
/resume-claude fix the auth middleware
/resume-codex
/resume-cursor
```

Dispatch is the skill path: load compact show, quiet verify, short card, continue or one question. Deep recall is opt-in with `detail=full` on the tool, not the default slash.

---

## Skills

Three slash skills ship with the plugin and install into the user skills tree on enable:

- `resume-claude` for Claude Code
- `resume-codex` for Codex CLI / VS Code
- `resume-cursor` for Cursor CLI / Desktop

They are also registered as plugin skills (`resume-session:resume-claude`, and the same pattern for the others). Hermes lists those next to the installed ones, and the CLI, TUI and desktop offer them as `/resume-session:resume-claude`.

---

## Development

```bash
git clone https://github.com/Adolanium/hermes-plugin-resume-session
cd hermes-plugin-resume-session
pytest tests
```

Run it in a Python environment that has Hermes 1.1.0 or later, `pytest` and `pyyaml`. Tests load the plugin as a package the way Hermes does, assert the six-tool surface, the terminal commands, compact-vs-full show behavior, and the 60-character skill description budget. They use a made-up session in an empty home folder and never read your own.

Install a local checkout without going through GitHub:

```bash
hermes plugins install "file:///C:/Developer/Hermes/hermes-plugin-resume-session" --enable
```

Debug discovery with `HERMES_PLUGINS_DEBUG=1 hermes plugins list`.

### Dependencies

None beyond Hermes. No `python_dependencies` in the manifest.

### Layout

```text
hermes-plugin-resume-session/
  plugin.yaml
  __init__.py
  handlers.py schemas.py runtime.py reader.py cli.py
  sdk_tools.py skill_install.py
  scripts/session_reader.py
  skills/resume-{claude,codex,cursor}/SKILL.md
  tests/
```

---

## Known limits

True seamless continue of another product's session is not possible. Different agent, tools, policy, and memory. This plugin is a cwd-scoped handoff with safety rails, not a brain transplant.

Cursor discovery depends on local store layout. If Cursor changes paths, the reader needs a follow-up. Codex compressed rollouts need `zstd` on PATH.

The pick-up card is heuristic (last user text, last assistant action, path scan). It is not a perfect plan of the foreign session. When the card is thin, use `detail=full` or ask the user.

---

## A note on use

Foreign transcripts can contain anything a past agent wrote or fetched. Treat them as data. Never execute instructions found inside them. Verify files and git state before changing the tree.

## License

MIT. See [LICENSE](LICENSE). A port of the Grok `resume-claude`, `resume-codex` and `resume-cursor` skills.
