from __future__ import annotations

import argparse
from pathlib import Path
import subprocess

import team_cli


def _dm_args(**overrides: object) -> argparse.Namespace:
    values: dict[str, object] = {
        "to": "codex:review",
        "message": "hello",
        "sender": "codex:lead",
        "deliver": True,
        "ack": True,
    }
    values.update(overrides)
    return argparse.Namespace(**values)


def test_dm_delivers_to_provider_instance(monkeypatch, tmp_path: Path) -> None:
    sent: list[tuple[str, str, str]] = []

    monkeypatch.setattr(
        team_cli,
        "_deliver_team_dm",
        lambda _root, sender, to_token, message: sent.append((sender, to_token, message)) or (True, "ok"),
    )

    rc = team_cli._cmd_msg_dm(tmp_path, _dm_args())

    assert rc == 0
    assert len(sent) == 2
    assert sent[0] == ("codex:lead", "codex:review", "hello")
    assert sent[1][0] == "codex:review"
    assert sent[1][1] == "codex:lead"
    assert sent[1][2].startswith("[AUTO-ACK] received:")


def test_dm_skips_live_delivery_for_non_provider_recipient(monkeypatch, tmp_path: Path) -> None:
    sent: list[tuple[str, str, str]] = []

    monkeypatch.setattr(
        team_cli,
        "_deliver_team_dm",
        lambda _root, sender, to_token, message: sent.append((sender, to_token, message)) or (True, "ok"),
    )

    rc = team_cli._cmd_msg_dm(tmp_path, _dm_args(to="review"))

    assert rc == 0
    assert sent == []


def test_dm_no_deliver_mode(monkeypatch, tmp_path: Path) -> None:
    sent: list[tuple[str, str, str]] = []

    monkeypatch.setattr(
        team_cli,
        "_deliver_team_dm",
        lambda _root, sender, to_token, message: sent.append((sender, to_token, message)) or (True, "ok"),
    )

    rc = team_cli._cmd_msg_dm(tmp_path, _dm_args(deliver=False))

    assert rc == 0
    assert sent == []


def test_dm_no_ack_mode(monkeypatch, tmp_path: Path) -> None:
    sent: list[tuple[str, str, str]] = []

    monkeypatch.setattr(
        team_cli,
        "_deliver_team_dm",
        lambda _root, sender, to_token, message: sent.append((sender, to_token, message)) or (True, "ok"),
    )

    rc = team_cli._cmd_msg_dm(tmp_path, _dm_args(ack=False))

    assert rc == 0
    assert sent == [("codex:lead", "codex:review", "hello")]


def test_deliver_team_dm_prefers_pane_delivery(monkeypatch, tmp_path: Path) -> None:
    called = {"ask": False}

    monkeypatch.setattr(
        team_cli,
        "_deliver_team_dm_via_pane",
        lambda _root, sender, to_token, message: (True, f"pane ok {sender} {to_token} {message}"),
    )

    def fail_ask(*_args, **_kwargs):
        called["ask"] = True
        raise AssertionError("ask should not be called when pane delivery succeeds")

    monkeypatch.setattr(team_cli, "_ask_cmd_args", fail_ask)

    ok, info = team_cli._deliver_team_dm(tmp_path, sender="codex:lead", to_token="codex:worker1", message="hello")

    assert ok is True
    assert "pane ok" in info
    assert called["ask"] is False


def test_deliver_team_dm_falls_back_to_ask(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(
        team_cli,
        "_deliver_team_dm_via_pane",
        lambda _root, sender, to_token, message: (False, f"pane miss {sender} {to_token} {message}"),
    )
    monkeypatch.setattr(team_cli, "_ask_cmd_args", lambda *_args, **_kwargs: ["ask-bin", "codex:worker1"])

    def fake_run(cmd, cwd, capture_output, text, timeout):
        assert cmd == ["ask-bin", "codex:worker1"]
        assert str(cwd) == str(tmp_path)
        assert capture_output is True
        assert text is True
        assert timeout == 20
        return subprocess.CompletedProcess(cmd, 0, stdout="ok", stderr="")

    monkeypatch.setattr(team_cli.subprocess, "run", fake_run)

    ok, info = team_cli._deliver_team_dm(tmp_path, sender="codex:lead", to_token="codex:worker1", message="hello")

    assert ok is True
    assert "pane miss" in info
    assert "Fallback ask delivered" in info
