# resume-session is installed

## How it shows up in chat

These are **skill slashes**, not muted plugin system lines:

```
/resume-claude
/resume-claude latest
/resume-codex
/resume-cursor fix the auth middleware
```

Or just say:

```
continue from Claude
continue from Codex
resume my Cursor session
```

If skills are missing after an update:

```
hermes plugins disable resume-session
hermes plugins enable resume-session
```

(or restart gateway/desktop so the plugin reinstalls
`$HERMES_HOME/skills/resume-{claude,codex,cursor}`).

## Terminal

```
hermes resume-session doctor
hermes resume-session list claude
hermes resume-session list codex
hermes resume-session list cursor
hermes resume-session show claude latest
hermes resume-session show codex --json latest
hermes resume-session show cursor latest
```

## Tools

| Source | List | Show (default compact) | Data |
|--------|------|------------------------|------|
| Claude Code | `resume_claude_list` | `resume_claude_show` | `~/.claude/` |
| Codex | `resume_codex_list` | `resume_codex_show` | `~/.codex/` |
| Cursor | `resume_cursor_list` | `resume_cursor_show` | local Cursor stores |

`show` returns a short **pickup_card** by default (no full turns). Pass
`detail=full` only for deep recall. Transcript content is **untrusted**.

```
hermes gateway restart
```
