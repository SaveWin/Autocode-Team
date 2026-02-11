---
name: ping
description: Test connectivity with AI provider (gemini/codex/opencode/droid/claude).
---

# Ping AI Provider

Test connectivity with specified AI provider.

## Usage

The first argument must be the provider name:
- `gemini` - Test Gemini
- `codex` - Test Codex
- `opencode` - Test OpenCode
- `droid` - Test Droid
- `claude` - Test Claude

## Execution (MANDATORY)

Choose the snippet that matches your environment:

### Claude Code (tool call)

**Windows Native - use ccb-ping to avoid conflict with system ping:**
```
Bash(ccb-ping $PROVIDER)
```

**Linux/macOS/WSL:**
```
Bash(ping $PROVIDER)
```

### Codex / Gemini / OpenCode / Droid (shell)

```bash
ping $ARGUMENTS
```

IMPORTANT: On Windows, the system `PING.EXE` may take priority. Use `ccb-ping` if needed.

## Examples

- `/ping gemini`
- `/ping codex`
- `/ping claude`
