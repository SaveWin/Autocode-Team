---
name: ask
description: Use when Gemini needs to send a request to another provider asynchronously; for teammate communication in the same repo prefer act team msg dm.
---

# Ask Provider (Gemini)

Send work to another provider or instance.

## Routing Rule

- Same repo teammate (`provider:instance`): use `act team msg dm`.
- Cross-provider async delegation: use `ask`.

## Teammate DM (preferred)

```bash
act team msg dm <provider:instance> "<message>" --from gemini:<self-instance>
```

## Ask (async delegation)

Use stdin (heredoc or pipe), not CLI message arguments:

```bash
CCB_CALLER=gemini ask <provider[:instance]> <<'EOF'
<message>
EOF
```

## Rules

- Dispatch once, then end turn.
- Do not run `pend` or `ping` in the same turn unless the user asks.
