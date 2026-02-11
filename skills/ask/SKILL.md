---
name: ask
description: Use when sending a request to another provider asynchronously; for teammate communication in the same repo prefer act team msg dm so messages appear in the teammate pane.
---

# Ask Provider

Send work to another provider or instance.

## Routing Rule

- Same repo teammate (`provider:instance`): use `act team msg dm`.
- Cross-provider async delegation: use `ask`.

## Teammate DM (preferred)

```bash
act team msg dm <provider:instance> "<message>" --from <provider:instance>
```

Notes:
- Default behavior includes live delivery to the running teammate pane.
- Add `--no-deliver` to write only to `plans/dm`.

## Ask (async delegation)

Choose the snippet that matches your environment.

### Claude Code (tool call)

```text
Bash(ask <provider[:instance]> "<message>")
```

### Codex / Gemini / OpenCode (shell)

```bash
CCB_CALLER=<current-provider> ask <provider[:instance]> <<'EOF'
<message>
EOF
```

### Droid (shell)

```bash
CCB_CALLER=droid command ask <provider[:instance]> <<'EOF'
<message>
EOF
```

## Rules

- Dispatch once, then end turn.
- Do not run `pend` or `ping` in the same turn unless the user asks.
