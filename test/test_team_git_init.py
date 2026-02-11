from __future__ import annotations

from pathlib import Path

import team_cli


def test_ensure_git_repo_initializes_when_missing(monkeypatch, tmp_path: Path) -> None:
    calls: list[tuple[list[str], Path]] = []

    def fake_run(cmd: list[str], cwd: Path):
        calls.append((list(cmd), cwd))
        if cmd[:2] == ["git", "init"]:
            (cwd / ".git").mkdir(parents=True, exist_ok=True)
            return 0, "initialized", ""
        return 1, "", "unexpected"

    monkeypatch.setattr(team_cli.shutil, "which", lambda name: "git-bin" if name == "git" else None)
    monkeypatch.setattr(team_cli, "_run_cmd", fake_run)

    ok, created, msg = team_cli._ensure_git_repo(tmp_path)

    assert ok is True
    assert created is True
    assert msg == ""
    assert (tmp_path / ".git").is_dir()
    assert calls == [(["git", "init"], tmp_path)]


def test_ensure_git_repo_skips_when_existing(monkeypatch, tmp_path: Path) -> None:
    (tmp_path / ".git").mkdir(parents=True, exist_ok=True)
    called = {"run": False}

    def fake_run(_cmd: list[str], _cwd: Path):
        called["run"] = True
        return 0, "", ""

    monkeypatch.setattr(team_cli, "_run_cmd", fake_run)

    ok, created, msg = team_cli._ensure_git_repo(tmp_path)

    assert ok is True
    assert created is False
    assert msg == ""
    assert called["run"] is False


def test_main_init_auto_git_init(monkeypatch, tmp_path: Path, capsys) -> None:
    monkeypatch.setattr(team_cli, "get_repo_root", lambda start=None: tmp_path)
    monkeypatch.setattr(team_cli, "_ensure_git_repo", lambda root: (True, True, "") if root == tmp_path else (False, False, "bad root"))
    monkeypatch.setattr(team_cli, "_cmd_init", lambda root: 0 if root == tmp_path else 2)

    rc = team_cli.main(["init"])

    assert rc == 0
    out = capsys.readouterr().out
    assert f"Initialized git repository: {tmp_path}" in out


def test_main_task_list_does_not_require_git(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(team_cli, "get_repo_root", lambda start=None: tmp_path)
    monkeypatch.setattr(team_cli, "_ensure_git_repo", lambda _root: (_ for _ in ()).throw(AssertionError("should not be called")))
    monkeypatch.setattr(team_cli, "_cmd_task_list", lambda _root, _args: 0)

    rc = team_cli.main(["task", "list"])

    assert rc == 0
