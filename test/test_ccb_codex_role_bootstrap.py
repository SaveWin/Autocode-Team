from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def _run_bootstrap(instance: str) -> tuple[str, str, str]:
    root = Path(__file__).resolve().parents[1]
    code = (
        "import importlib.util,importlib.machinery;"
        "ldr=importlib.machinery.SourceFileLoader('ccbmod','ccb');"
        "spec=importlib.util.spec_from_loader('ccbmod',ldr);"
        "m=importlib.util.module_from_spec(spec);"
        "spec.loader.exec_module(m);"
        f"a=m.AILauncher(providers=['codex'],provider_instances={{'codex':'{instance}'}});"
        "print(a._build_codex_start_cmd());"
        "env=a._managed_env_overrides('codex');"
        "print(env['CCB_PROVIDER_KEY']);"
        "print(env['CCB_ROLE']);"
    )
    cp = subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(root),
        capture_output=True,
        text=True,
    )
    assert cp.returncode == 0, cp.stderr
    lines = [line.strip() for line in (cp.stdout or "").splitlines() if line.strip()]
    assert len(lines) >= 3
    return lines[0], lines[1], lines[2]


def test_codex_lead_bootstrap_prompt_and_env() -> None:
    cmd, provider_key, role = _run_bootstrap("lead")
    assert "You are codex:lead" in cmd
    assert "act team lead <goal>" in cmd
    assert provider_key == "codex:lead"
    assert role == "lead"


def test_codex_worker_bootstrap_prompt_and_env() -> None:
    cmd, provider_key, role = _run_bootstrap("worker2")
    assert "You are codex:worker2" in cmd
    assert "assigned by codex:lead" in cmd
    assert provider_key == "codex:worker2"
    assert role == "worker"
