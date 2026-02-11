---
name: mounted
description: Report which ACT providers are mounted (session exists AND daemon is online). Outputs JSON.
---

# Mounted Providers

Reports which ACT providers are considered "mounted" for the current project.

## Definition

`mounted = has_session && daemon_on`

## Execution

Choose the snippet that matches your environment:

### Claude Code (tool call)

```
Bash(ccb-mounted)
```

### Codex / Gemini / OpenCode / Droid (shell)

```bash
ccb-mounted
```
