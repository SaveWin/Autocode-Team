# Team Collaboration Workflow

This document describes the lightweight collaboration workflow backed by `act team`.

`act` is the primary command name for this project, so every command below uses `act team ...`.

## Lead Mode

Start from one user goal and let `codex:lead` orchestrate workers, review, and verify automatically:

```bash
act team lead "<goal>" --provider codex --dir .worktrees --auto-ignore
```

Fast mode (single worker, no review/verify):

```bash
act team lead "<goal>" --provider codex --fast --max-workers 1 --dir .worktrees --auto-ignore
```

## Init

Initialize project-local collaboration files:

```bash
act team init
```

This creates:
- `plans/tasks.json`
- `plans/locks.json`
- `plans/broadcast.log`
- `plans/dm/`

## Tasks

Add a task:

```bash
act team task add "Implement feature X" --files "lib/a.py,lib/b.py" --risk medium
```

Claim a task:

```bash
act team task claim T20260210-123456-123 --owner alice
```

List tasks:

```bash
act team task list
```

Update task status:

```bash
act team task set T20260210-123456-123 --status done
```

## Messaging

Broadcast:

```bash
act team msg broadcast "Heads-up: editing lib/team_cli.py" --from alice
```

Direct message:

```bash
act team msg dm bob "Can you review task T...?" --from alice
```

## File Locks

Lock a file:

```bash
act team lock lib/team_cli.py --owner alice --task T20260210-123456-123
```

Unlock a file:

```bash
act team unlock lib/team_cli.py --owner alice
```

List current locks:

```bash
act team locks
```

## Team Recommendation

Generate a suggested team size and roles based on open tasks:

```bash
act team recommend
```

## Worktrees (Superpowers Style)

Create an isolated worktree:

```bash
act team worktree feature/cli-workflow --dir .worktrees --auto-ignore
```

Optional setup and test:

```bash
act team worktree feature/cli-workflow --dir .worktrees --setup --run-tests
```

## Spawn Teammate Instance

Create a worktree and spawn a new AI instance in a split pane:

```bash
act team spawn codex:review --dir .worktrees --auto-ignore
```

Spawn in the current repo without creating a worktree:

```bash
act team spawn codex:review --no-worktree
```

## Plan Template (Superpowers writing-plans)

Create a plan document:

```bash
act team plan "CLI Task Workflow" --goal "Define task lifecycle and messaging"
```

## Dispatch Parallel Tasks

Suggest parallel task groups from `plans/tasks.json`:

```bash
act team dispatch
```
