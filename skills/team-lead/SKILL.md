---
name: team-lead
description: Use when acting as lead for a codex teammate team in this repository. The lead receives a user goal, decides team size, dispatches tasks, and coordinates review/verify.
---

# Team Lead Workflow

Use this skill when the user gives a goal and expects one lead Codex to run a Codex team.

## Core Behavior

- The user talks to `codex:lead` only.
- `codex:lead` decides whether teammates are needed.
- Teammates are created only when required by the goal.
- `codex:review` and `codex:verify` are used for quality gates unless speed-only mode is requested.

## Default Orchestration Command

```bash
act team lead "<goal>" --provider codex --dir .worktrees --auto-ignore
```

This command will:
- Initialize git automatically if needed.
- Generate initial tasks from the goal when no ready tasks exist.
- Spawn worker teammates.
- Spawn `codex:review` and `codex:verify` by default.
- Deliver assignment DMs.

## Fast Mode

```bash
act team lead "<goal>" --provider codex --fast --max-workers 1 --dir .worktrees --auto-ignore
```

## Day-2 Operations

Check task progress:

```bash
act team task list --sort status
```

Send direct teammate instructions:

```bash
act team msg dm codex:worker1 "<instruction>" --from codex:lead
```

Communication protocol:
- Use English and ASCII for teammate DM/task labels to avoid terminal encoding issues.
- Keep path/branch/command tokens ASCII-only.

Use locks before overlapping edits:

```bash
act team lock <file> --owner codex:worker1 --task <task_id>
```

```bash
act team unlock <file> --owner codex:worker1
```
