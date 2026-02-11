from __future__ import annotations

import argparse
from pathlib import Path

import team_cli


class _FakeBackend:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    def create_pane(
        self,
        cmd: str,
        cwd: str,
        direction: str = "right",
        percent: int = 50,
        parent_pane: str | None = None,
    ) -> str:
        self.calls.append(
            {
                "cmd": cmd,
                "cwd": cwd,
                "direction": direction,
                "percent": percent,
                "parent_pane": parent_pane,
            }
        )
        return "pane-1"


def _spawn_args(**overrides: object) -> argparse.Namespace:
    values: dict[str, object] = {
        "target": "codex:review",
        "instance": "",
        "no_worktree": False,
        "branch": "",
        "dir": ".worktrees",
        "existing": False,
        "auto_ignore": True,
        "setup": False,
        "run_tests": False,
        "test_cmd": "",
        "direction": "right",
        "percent": 50,
        "resume": False,
        "auto": False,
        "current_lead": False,
    }
    values.update(overrides)
    return argparse.Namespace(**values)


def test_spawn_does_not_start_current_lead_by_default(monkeypatch, tmp_path: Path) -> None:
    backend = _FakeBackend()
    started: list[tuple[list[str], str | None]] = []

    monkeypatch.setattr(team_cli, "ensure_team_layout", lambda _root: None)
    monkeypatch.setattr(team_cli, "get_backend", lambda: backend)
    monkeypatch.setattr(team_cli.shutil, "which", lambda name: "ccb-bin" if name == "ccb" else None)
    monkeypatch.setattr(
        team_cli,
        "_create_worktree",
        lambda _root, _args, reuse_existing_target=False: (tmp_path / ".worktrees" / "agent" / "codex-review", 0, ""),
    )
    monkeypatch.setattr(
        team_cli.subprocess,
        "call",
        lambda argv, cwd=None: started.append((list(argv), cwd)) or 0,
    )

    rc = team_cli._cmd_spawn(tmp_path, _spawn_args())

    assert rc == 0
    assert len(backend.calls) == 1
    assert "codex:review" in str(backend.calls[0]["cmd"])
    assert started == []


def test_spawn_starts_current_lead_when_enabled(monkeypatch, tmp_path: Path) -> None:
    backend = _FakeBackend()
    started: list[tuple[list[str], str | None]] = []

    monkeypatch.setattr(team_cli, "ensure_team_layout", lambda _root: None)
    monkeypatch.setattr(team_cli, "get_backend", lambda: backend)
    monkeypatch.setattr(team_cli.shutil, "which", lambda name: "ccb-bin" if name == "ccb" else None)
    monkeypatch.setattr(
        team_cli,
        "_create_worktree",
        lambda _root, _args, reuse_existing_target=False: (tmp_path / ".worktrees" / "agent" / "codex-review", 0, ""),
    )
    monkeypatch.setattr(
        team_cli.subprocess,
        "call",
        lambda argv, cwd=None: started.append((list(argv), cwd)) or 0,
    )

    rc = team_cli._cmd_spawn(tmp_path, _spawn_args(current_lead=True))

    assert rc == 0
    assert len(backend.calls) == 1
    assert len(started) == 1
    assert started[0][0] == ["ccb-bin", "codex:lead"]
    assert Path(str(started[0][1])) == tmp_path


def test_spawn_initializes_project_anchor_in_worktree(monkeypatch, tmp_path: Path) -> None:
    backend = _FakeBackend()
    target = tmp_path / ".worktrees" / "agent" / "codex-worker1"

    monkeypatch.setattr(team_cli, "ensure_team_layout", lambda _root: None)
    monkeypatch.setattr(team_cli, "get_backend", lambda: backend)
    monkeypatch.setattr(team_cli.shutil, "which", lambda name: "ccb-bin" if name == "ccb" else None)
    monkeypatch.setattr(
        team_cli,
        "_create_worktree",
        lambda _root, _args, reuse_existing_target=False: (target, 0, ""),
    )

    rc = team_cli._cmd_spawn(tmp_path, _spawn_args(target="codex:worker1"))

    assert rc == 0
    assert (target / ".ccb").is_dir()
    assert len(backend.calls) == 1
