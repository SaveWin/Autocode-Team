from __future__ import annotations

import argparse
from pathlib import Path

import team_cli


def _lead_args(**overrides: object) -> argparse.Namespace:
    values: dict[str, object] = {
        "goal": "implement login and tests",
        "provider": "codex",
        "lead_instance": "lead",
        "max_workers": 3,
        "fast": False,
        "no_deliver": False,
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
    }
    values.update(overrides)
    return argparse.Namespace(**values)


def test_lead_maps_to_auto_defaults(monkeypatch, tmp_path: Path) -> None:
    captured: list[argparse.Namespace] = []

    monkeypatch.setattr(
        team_cli,
        "_cmd_auto",
        lambda _root, auto_args: captured.append(auto_args) or 0,
    )

    rc = team_cli._cmd_lead(tmp_path, _lead_args())

    assert rc == 0
    assert len(captured) == 1
    auto_args = captured[0]
    assert auto_args.provider == "codex"
    assert auto_args.goal == "implement login and tests"
    assert auto_args.with_review is True
    assert auto_args.with_verify is True
    assert auto_args.deliver is True


def test_lead_fast_mode_disables_review_and_verify(monkeypatch, tmp_path: Path) -> None:
    captured: list[argparse.Namespace] = []

    monkeypatch.setattr(
        team_cli,
        "_cmd_auto",
        lambda _root, auto_args: captured.append(auto_args) or 0,
    )

    rc = team_cli._cmd_lead(
        tmp_path,
        _lead_args(fast=True, no_deliver=True, max_workers=1),
    )

    assert rc == 0
    assert len(captured) == 1
    auto_args = captured[0]
    assert auto_args.max_workers == 1
    assert auto_args.with_review is False
    assert auto_args.with_verify is False
    assert auto_args.deliver is False

