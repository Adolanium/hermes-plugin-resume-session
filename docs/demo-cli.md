# CLI demo (real Hermes)

Captured with the installed `hermes` binary against a real Claude Code session
on `C:\Developer\Projects\agdb`. Not mocked.

Replay anytime:

```powershell
pwsh scripts/demo-cli.ps1 -Project C:\Developer\Projects\agdb
```

## Transcript

```text
PS C:\Developer\Projects\agdb> hermes resume-session doctor
reader script: .../plugins/resume-session/scripts/session_reader.py (ok)
claude config: C:\Users\Admin\.claude (present)
  projects: 22 entries
codex home: C:\Users\Admin\.codex (present)
  zstd on PATH: yes
cursor: discovery via list probe (CLI + Desktop stores)
  claude sessions for cwd: 1
  codex sessions for cwd: 0
  cursor sessions for cwd: 0
doctor: ok

PS C:\Developer\Projects\agdb> hermes resume-session list claude --cwd .
claude sessions for C:\Developer\Projects\agdb:
  bda9f593-d05c-4619-967e-0d373e77d061  2026-08-11T18:58:39.263000+00:00
PROMPT.md review

PS C:\Developer\Projects\agdb> hermes resume-session show claude latest --cwd . --compact
**Resume** — claude `bda9f593-d05c-4619-967e-0d373e77d061` (PROMPT.md review)
**Goal** — PROMPT.md review
**Stop** — Last user: (none). Last assistant: CI is green on 858a9e4, all jobs
passed. The data-driven report is fully shipped and verified.
**Disk** — verify branch/diff/files quietly, then fill this line
(transcript branch was `HEAD`)
**Warnings** — Skipped 96 unknown Claude record(s) without interpreting their
payloads.
**Open** — (only unfinished work; omit line if none)
**Next** — one action you will take now, or one yes/no if unclear
```

`--compact` is the CLI twin of the Desktop agent tool default: pick-up card,
no full turn dump. Omit it for the classic inert transcript inspect view.

## Desktop vs CLI

| Surface | How you invoke | What you should see |
|---------|----------------|---------------------|
| Desktop | `/resume-claude` | Agent calls `resume_claude_show`, quiet verify, card |
| CLI | `hermes resume-session show … --compact` | Same card shape, no chat chrome |

For a GIF or README embed, CLI is easier to crop and retime. Desktop still
wins for "this is Hermes" branding if the card lands fully on screen.
