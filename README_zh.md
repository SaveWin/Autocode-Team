<div align="center">
  <h1>✨ Autocode Team</h1>
  <p><strong>终端中的 Lead 驱动 AI 工程团队</strong></p>
  <p>🧠 单入口对话 · 🤝 动态队友编排 · ✅ Review / Verify 默认收口</p>
  <p>
    <img alt="License" src="https://img.shields.io/badge/License-AGPL--3.0-111827?style=for-the-badge&logo=gnu" />
    <img alt="Python" src="https://img.shields.io/badge/Python-3.10+-111827?style=for-the-badge&logo=python" />
    <img alt="Platform" src="https://img.shields.io/badge/Platform-Windows%20%7C%20Linux%20%7C%20macOS-111827?style=for-the-badge" />
    <img alt="Command" src="https://img.shields.io/badge/Command-act-111827?style=for-the-badge&logo=gnubash" />
  </p>
</div>

<div align="center">
<a href="README.md">English</a> · 简体中文
</div>

## 🌌 项目定位

Autocode Team（`act`）是一个面向软件交付的终端原生 AI 编排系统。
你给 lead 目标，lead 负责组建并驱动团队完成交付。

- 🎯 单控制点：用户只和 `*:lead` 对话。
- 🧩 动态编制：lead 决定是否拉起队友及数量。
- 🛡️ 并行安全：锁机制 + worktree 约束。
- 🧪 质量闭环：实现、评审、验证三位一体。

## 🏗️ 技术基座

Autocode Team 基于两层成熟能力构建：

- `ccb` 运行时：provider 会话、pane 生命周期、消息传输、进程控制。
- `Superpowers` 工作流思想：计划驱动、角色分工、验证优先收口。

最终统一为一套协议与一个命令入口：`act`。

## 🌐 团队支持

在同一套协议下，Autocode Team 支持多 provider 团队：

- `codex` 团队
- `gemini` 团队
- `claude` 团队
- `droid` 及其他已配置 provider

协作方式一致，只需切换 provider token。

## 🧭 架构总览

```text
用户目标
   │
   ▼
Lead 会话 (*:lead)
   │  (分析 / 规划 / 拆解)
   ├────────▶ Worker 队友
   ├────────▶ Review 队友
   └────────▶ Verify 队友
         │
         ▼
任务 + DM + 锁日志 (plans/*)
         │
         ▼
完成关口 (done + review + verify)
```

## ⚙️ 环境要求

- Python `3.10+`
- Git
- 终端环境
- Windows：推荐 WezTerm
- Linux/macOS：tmux 或 WezTerm

## 📦 安装

### Linux / macOS

```bash
git clone <your-repo-url> Autocode_Team
cd Autocode_Team
./install.sh install
```

### Windows（PowerShell）

```powershell
git clone <your-repo-url> Autocode_Team
cd Autocode_Team
.\install.cmd install
```

安装后请重启终端，使 PATH 变更生效。

## 🚀 快速开始

启动 lead：

```bash
act codex
```

然后直接和 `codex:lead` 对话：

- 描述目标
- 说明约束
- 明确交付标准

随后由 **codex 团队**（`codex:lead` + 动态 codex 队友）自动完成团队编排。
常规流程下你不需要手工执行团队调度命令。

## 🎛️ 命令体系

### 👤 用户命令

```bash
act codex
act gemini
act claude
act version
act update
act kill
```

### 🛠️ 可选维护命令

```bash
act superpowers status
act superpowers update
```

### 🤖 内部控制平面（由 Lead 自动调用）

<details>
<summary><strong>🔽 展开完整内部命令参考 (act team)</strong></summary>

这些命令属于编排控制平面。
常规使用由 lead 自动调用。
手工执行仅用于高级调试、运维接管或协议实验。

#### 顶层编排控制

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

#### 任务生命周期

```bash
act team task add ...
act team task list
act team task show ...
act team task claim ...
act team task set ...
```

#### 团队消息通信

```bash
act team msg broadcast ...
act team msg dm ...
```

#### 文件并发锁

```bash
act team lock <path> [--owner NAME --task TASK_ID --force]
act team unlock <path> [--owner NAME --force]
act team locks
```

</details>

## 🔐 协作协议

- 📌 任务状态：`open -> claimed -> in_progress -> blocked|done|cancelled`
- 📨 传输格式：`[TEAM DM] from <sender>: <message>`
- 🔤 协议文本建议：English/ASCII（跨终端稳定性更高）
- 🧱 并行纪律：编辑前加锁，收尾后解锁
- ✅ 完成条件：必要任务完成、锁释放、验证结果回传

## 🧯 故障排查

<details>
<summary><strong>🔽 常见问题与处理</strong></summary>

### 1) 为什么元数据目录仍然是 `.ccb/`？

为兼容既有 runtime 与生态工具链。

### 2) 为什么 `act -h` 还会出现 `ccb` 字样？

内部解析器仍兼容 `ccb`，对外品牌和工作流是 `act`。

### 3) 终端出现乱码怎么办？

请确认终端编码为 UTF-8，并避免使用 legacy code page。

### 4) lead 提示没有可用队友？

检查会话状态与 `plans/` 日志。
仅在人工介入时再使用 `act team msg dm ... --deliver`。

</details>

## 📄 许可证

本项目采用 **AGPL-3.0**。
详见 `LICENSE`。
