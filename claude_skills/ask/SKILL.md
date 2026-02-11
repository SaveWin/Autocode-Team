---
name: ask
description: Use when Claude needs to send a request to another provider asynchronously; for teammate communication in the same repo prefer act team msg dm.
---

# Ask Provider (Claude)

Send work to another provider or instance.

## Routing Rule

- Same repo teammate (`provider:instance`): use `act team msg dm`.
- Cross-provider async delegation: use `ask`.

## Teammate DM (preferred)

```text
Bash(act team msg dm <provider:instance> "<message>" --from claude:<self-instance>)
```

## Ask (async delegation)

```text
Bash(ask <provider[:instance]> "<message>")
```

## Rules

- Dispatch once, then end turn.
- Do not run `pend` or `ping` in the same turn unless the user asks.
