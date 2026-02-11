from __future__ import annotations

import argparse
from pathlib import Path

import team_cli


def _auto_args(**overrides: object) -> argparse.Namespace:
    values: dict[str, object] = {
        "provider": "codex",
        "lead_instance": "lead",
        "max_workers": 3,
        "goal": "",
        "with_review": True,
        "with_verify": True,
        "no_worktree": False,
        "branch_prefix": "agent",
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
        "deliver": True,
    }
    values.update(overrides)
    return argparse.Namespace(**values)


def test_auto_spawns_workers_and_quality_roles(monkeypatch, tmp_path: Path) -> None:
    data = {
        "version": 1,
        "tasks": [
            {
                "id": "T1",
                "title": "implement api",
                "desc": "",
                "files": ["lib/a.py"],
                "risk": "medium",
                "deps": [],
                "owner": "",
                "status": "open",
                "created_at": "x",
                "updated_at": "x",
            },
            {
                "id": "T2",
                "title": "implement ui",
                "desc": "",
                "files": ["lib/b.py"],
                "risk": "low",
                "deps": [],
                "owner": "",
                "status": "open",
                "created_at": "x",
                "updated_at": "x",
            },
        ],
    }
    spawned: list[str] = []
    delivered: list[str] = []
    saved: list[dict] = []

    monkeypatch.setattr(team_cli, "ensure_team_layout", lambda _root: {"tasks": False, "locks": False, "broadcast": False, "dm": True})
    monkeypatch.setattr(team_cli, "load_tasks", lambda _root: data)
    monkeypatch.setattr(team_cli, "save_tasks", lambda _root, payload: saved.append(payload))

    def _fake_spawn(_root: Path, spawn_args: argparse.Namespace) -> int:
        spawned.append(str(spawn_args.target))
        return 0

    monkeypatch.setattr(team_cli, "_cmd_spawn", _fake_spawn)
    monkeypatch.setattr(
        team_cli,
        "_deliver_team_dm",
        lambda _root, sender, to_token, message: delivered.append(f"{sender}->{to_token}") or (True, "ok"),
    )

    rc = team_cli._cmd_auto(tmp_path, _auto_args())

    assert rc == 0
    assert spawned == ["codex:worker1", "codex:worker2", "codex:review", "codex:verify"]
    assert delivered == [
        "codex:lead->codex:worker1",
        "codex:lead->codex:worker2",
        "codex:lead->codex:review",
        "codex:lead->codex:verify",
    ]
    assert data["tasks"][0]["owner"] == "codex:worker1"
    assert data["tasks"][1]["owner"] == "codex:worker2"
    assert data["tasks"][0]["status"] == "claimed"
    assert data["tasks"][1]["status"] == "claimed"
    assert len(saved) == 1


def test_auto_respects_max_workers_and_role_toggles(monkeypatch, tmp_path: Path) -> None:
    data = {
        "version": 1,
        "tasks": [
            {
                "id": "T1",
                "title": "task1",
                "desc": "",
                "files": [],
                "risk": "low",
                "deps": [],
                "owner": "",
                "status": "open",
                "created_at": "x",
                "updated_at": "x",
            },
            {
                "id": "T2",
                "title": "task2",
                "desc": "",
                "files": [],
                "risk": "low",
                "deps": [],
                "owner": "",
                "status": "open",
                "created_at": "x",
                "updated_at": "x",
            },
        ],
    }
    spawned: list[str] = []

    monkeypatch.setattr(team_cli, "ensure_team_layout", lambda _root: {"tasks": False, "locks": False, "broadcast": False, "dm": True})
    monkeypatch.setattr(team_cli, "load_tasks", lambda _root: data)
    monkeypatch.setattr(team_cli, "save_tasks", lambda _root, payload: None)
    monkeypatch.setattr(team_cli, "_deliver_team_dm", lambda *_args, **_kwargs: (True, "ok"))
    monkeypatch.setattr(team_cli, "_cmd_spawn", lambda _root, spawn_args: spawned.append(str(spawn_args.target)) or 0)

    rc = team_cli._cmd_auto(
        tmp_path,
        _auto_args(max_workers=1, with_review=False, with_verify=False),
    )

    assert rc == 0
    assert spawned == ["codex:worker1"]
    assert data["tasks"][0]["owner"] == "codex:worker1"
    assert data["tasks"][1]["owner"] == ""


def test_auto_generates_tasks_from_goal_when_no_ready_tasks(monkeypatch, tmp_path: Path) -> None:
    data = {"version": 1, "tasks": []}
    spawned: list[str] = []

    monkeypatch.setattr(team_cli, "ensure_team_layout", lambda _root: {"tasks": False, "locks": False, "broadcast": False, "dm": True})
    monkeypatch.setattr(team_cli, "load_tasks", lambda _root: data)
    monkeypatch.setattr(team_cli, "save_tasks", lambda _root, payload: None)
    monkeypatch.setattr(team_cli, "_deliver_team_dm", lambda *_args, **_kwargs: (True, "ok"))
    monkeypatch.setattr(team_cli, "_cmd_spawn", lambda _root, spawn_args: spawned.append(str(spawn_args.target)) or 0)

    rc = team_cli._cmd_auto(
        tmp_path,
        _auto_args(max_workers=2, goal="build api; add tests", with_review=False, with_verify=False),
    )

    assert rc == 0
    assert spawned == ["codex:worker1", "codex:worker2"]
    assert len(data["tasks"]) == 2
    assert data["tasks"][0]["owner"] == "codex:worker1"
    assert data["tasks"][1]["owner"] == "codex:worker2"
    assert data["tasks"][0]["status"] == "claimed"
    assert data["tasks"][1]["status"] == "claimed"


def test_auto_dm_uses_ascii_protocol_message(monkeypatch, tmp_path: Path) -> None:
    data = {
        "version": 1,
        "tasks": [
            {
                "id": "T1",
                "title": "修复登录乱码",
                "desc": "",
                "files": ["lib/模块.py"],
                "risk": "medium",
                "deps": [],
                "owner": "",
                "status": "open",
                "created_at": "x",
                "updated_at": "x",
            }
        ],
    }
    messages: list[str] = []

    monkeypatch.setattr(team_cli, "ensure_team_layout", lambda _root: {"tasks": False, "locks": False, "broadcast": False, "dm": True})
    monkeypatch.setattr(team_cli, "load_tasks", lambda _root: data)
    monkeypatch.setattr(team_cli, "save_tasks", lambda _root, payload: None)
    monkeypatch.setattr(team_cli, "_cmd_spawn", lambda _root, _args: 0)
    monkeypatch.setattr(
        team_cli,
        "_deliver_team_dm",
        lambda _root, sender, to_token, message: messages.append(message) or (True, "ok"),
    )

    rc = team_cli._cmd_auto(
        tmp_path,
        _auto_args(max_workers=1, with_review=False, with_verify=False),
    )

    assert rc == 0
    assert messages
    msg = messages[0]
    assert all(ord(ch) < 128 for ch in msg)
    assert "Open plans/tasks.json for full details." in msg


def test_goal_titles_non_ascii_fallback_to_english() -> None:
    titles = team_cli._goal_titles("修复登录乱码；补充测试")
    assert titles == ["Goal item 1", "Goal item 2"]
