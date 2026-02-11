---
name: ask
description: Use when Droid needs to send a request to another provider asynchronously; for teammate communication in the same repo prefer act team msg dm.
---

# Ask Provider (Droid)

Send work to another provider or instance.

## Routing Rule

- Same repo teammate (`provider:instance`): use `act team msg dm`.
- Cross-provider async delegation: use `ask`.

## Teammate DM (preferred)

```bash
act team msg dm <provider:instance> "<message>" --from droid:<self-instance>
```

## Ask (async delegation)

Use stdin (heredoc or pipe), not CLI message arguments:

```bash
CCB_CALLER=droid command ask <provider[:instance]> <<'EOF'
<message>
EOF
```

## Rules

- Dispatch once, then end turn.
- Do not run `pend` or `ping` in the same turn unless the user asks.
