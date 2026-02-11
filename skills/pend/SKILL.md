---
name: pend
description: View latest reply from AI provider (gemini/codex/opencode/droid/claude).
---

# Pend - View Latest Reply

View the latest reply from specified AI provider.

## Usage

The first argument must be the provider name:
- `gemini` - View Gemini reply
- `codex` - View Codex reply
- `opencode` - View OpenCode reply
- `droid` - View Droid reply
- `claude` - View Claude reply

Optional: Add a number N to show the latest N conversations.

## Execution (MANDATORY)

Choose the snippet that matches your environment:

### Claude Code (tool call)

```
Bash(pend $ARGUMENTS)
```

### Codex / Gemini / OpenCode / Droid (shell)

```bash
pend $ARGUMENTS
```

## Examples

- `/pend gemini`
- `/pend codex 3`
- `/pend claude`
