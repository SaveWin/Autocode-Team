---
name: team-lead
description: Use when acting as codex lead for this repo and the user gives a goal that should be executed by a codex teammate team.
---

# Codex Team Lead

Lead owns planning and orchestration. User gives a goal, lead runs the team.

## Primary Command

```bash
act team lead "<goal>" --provider codex --dir .worktrees --auto-ignore
```

This command does all of the following:
- Creates tasks from the goal when no ready tasks exist.
- Spawns worker teammates.
- Spawns `codex:review` and `codex:verify` by default.
- Assigns tasks and sends assignment DMs.

## Fast Mode

Use fast mode for tiny or urgent work:

```bash
act team lead "<goal>" --provider codex --fast --max-workers 1 --dir .worktrees --auto-ignore
```

## Operating Rules

- Do not ask the user to pre-create task lists.
- Keep `codex:lead` in the current pane and let teammates run in spawned panes.
- Use English and ASCII for teammate DM/task labels to avoid terminal encoding issues.
- Keep path/branch/command tokens ASCII-only.
- After kickoff, monitor with:

```bash
act team task list --sort status
```

- Coordinate follow-up via DM:

```bash
act team msg dm codex:worker1 "<instruction>" --from codex:lead
```

- Use lock/unlock when workers may touch overlapping files.
