<div align="center">
  <h1>✨ Autocode Team</h1>
  <p><strong>A Lead-Driven AI Engineering Team in Your Terminal</strong></p>
  <p>🧠 One lead conversation · 🤝 Dynamic teammate orchestration · ✅ Review and verify by default</p>
  <p>
    <img alt="License" src="https://img.shields.io/badge/License-AGPL--3.0-111827?style=for-the-badge&logo=gnu" />
    <img alt="Python" src="https://img.shields.io/badge/Python-3.10+-111827?style=for-the-badge&logo=python" />
    <img alt="Platform" src="https://img.shields.io/badge/Platform-Windows%20%7C%20Linux%20%7C%20macOS-111827?style=for-the-badge" />
    <img alt="Command" src="https://img.shields.io/badge/Command-act-111827?style=for-the-badge&logo=gnubash" />
  </p>
</div>

<div align="center">
English · <a href="README_zh.md">简体中文</a>
</div>

## 🌌 Product Positioning

Autocode Team (`act`) is a terminal-native orchestration system for software delivery.
You give goals to a lead agent. The lead builds and runs the team.

- 🎯 Single control point: user talks to `*:lead` only.
- 🧩 Dynamic staffing: lead decides how many teammates are needed.
- 🛡️ Safer parallel work: lock + worktree discipline.
- 🧪 Quality closure: implementation, review, and verification.

## 🏗️ Built On Proven Foundations

Autocode Team is built from two mature layers:

- `ccb` runtime for provider sessions, pane lifecycle, messaging, and process control.
- `Superpowers` workflow concepts for planning, delegation, and verification-first completion.

Autocode Team unifies them into one protocol and one command surface: `act`.

## 🌐 Team Support

Autocode Team supports multiple provider teams under the same protocol:

- `codex` team
- `gemini` team
- `claude` team
- `droid` / other configured providers

The workflow stays the same. Only provider token changes.

## 🧭 Architecture At A Glance

```text
User Goal
   │
   ▼
Lead Session (*:lead)
   │  (analyze / plan / split)
   ├────────▶ Worker Teammates
   ├────────▶ Review Teammate
   └────────▶ Verify Teammate
         │
         ▼
Task + DM + Lock logs (plans/*)
         │
         ▼
Completion Gate (done + review + verify)
```

## ⚙️ Requirements

- Python `3.10+`
- Git
- Terminal
- Windows: WezTerm recommended
- Linux/macOS: tmux or WezTerm

## 📦 Installation

### Linux / macOS

```bash
git clone <your-repo-url> Autocode_Team
cd Autocode_Team
./install.sh install
```

### Windows (PowerShell)

```powershell
git clone <your-repo-url> Autocode_Team
cd Autocode_Team
.\install.cmd install
```

After install, restart terminal so PATH updates take effect.

## 🚀 Quick Start

Start a lead session:

```bash
act codex
```

Then chat with `codex:lead`:

- Describe your goal
- State constraints
- Confirm expected output

The **codex team** (`codex:lead` + dynamic codex teammates) handles orchestration automatically.
You do not need to manually run team scheduling commands in normal workflow.

## 🎛️ Command Surface

### 👤 User-Facing Commands

```bash
act codex
act gemini
act claude
act version
act update
act kill
```

### 🛠️ Optional Maintenance

```bash
act superpowers status
act superpowers update
```

### 🤖 Internal Control Plane (Auto-Invoked by Lead)

<details>
<summary><strong>🔽 Expand Full Internal Command Reference (`act team`)</strong></summary>

These commands are orchestration controls.
In standard usage, they are invoked by lead automatically.
Manual use is for advanced debugging, operator intervention, or protocol experiments.

#### Top-Level Orchestration

```bash
act team init
act team recommend
act team worktree <branch> [--dir DIR --existing --auto-ignore --setup --run-tests --test-cmd CMD]
act team spawn [target] [--instance NAME --no-worktree --branch BRANCH --dir DIR --existing --auto-ignore --setup --run-tests --test-cmd CMD --direction right|bottom --percent N --resume --auto --current-lead --no-current-lead]
act team auto [--provider TOKEN --lead-instance NAME --max-workers N --goal TEXT --with-review --no-review --with-verify --no-verify --deliver --no-deliver --no-worktree --branch-prefix PREFIX --dir DIR --existing --auto-ignore --setup --run-tests --test-cmd CMD --direction right|bottom --percent N --resume --auto]
act team lead "<goal>" [--provider TOKEN --lead-instance NAME --max-workers N --fast --no-deliver --no-worktree --branch-prefix PREFIX --dir DIR --existing --auto-ignore --setup --run-tests --test-cmd CMD --direction right|bottom --percent N --resume --auto]
act team plan <feature> [--goal TEXT --arch TEXT --tech TEXT --force]
act team dispatch
```

#### Task Lifecycle

```bash
act team task add ...
act team task list
act team task show ...
act team task claim ...
act team task set ...
```

#### Team Messaging

```bash
act team msg broadcast ...
act team msg dm ...
```

#### File Concurrency Locks

```bash
act team lock <path> [--owner NAME --task TASK_ID --force]
act team unlock <path> [--owner NAME --force]
act team locks
```

</details>

## 🔐 Collaboration Protocol

- 📌 Task states: `open -> claimed -> in_progress -> blocked|done|cancelled`
- 📨 Transport format: `[TEAM DM] from <sender>: <message>`
- 🔤 Recommended protocol language: English/ASCII (better cross-terminal stability)
- 🧱 Parallel safety: lock before edit, unlock after merge
- ✅ Completion gate: required tasks done, locks released, verification reported

## 🧯 Troubleshooting

<details>
<summary><strong>🔽 Common Issues and Fixes</strong></summary>

### 1) Why is metadata still under `.ccb/`?

For compatibility with existing runtime and ecosystem tooling.

### 2) Why does `act` still show `ccb` in help text?

The runtime parser remains `ccb`-compatible internally.
External command, branding, and workflow are `act`.

### 3) Terminal shows mojibake (garbled characters)

Set terminal encoding to UTF-8 and avoid legacy code pages.

### 4) Lead says no teammates found

Check active session and team logs in `plans/`.
Use `act team msg dm ... --deliver` only for manual intervention cases.

</details>

## 📄 License

This project is licensed under **AGPL-3.0**.
See `LICENSE` for full terms.
