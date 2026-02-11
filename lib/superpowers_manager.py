from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple


PROVIDERS = ("claude", "codex", "gemini", "droid")


def resolve_repo(script_dir: Path) -> Optional[Path]:
    env_dir = (os.environ.get("CCB_SUPERPOWERS_DIR") or "").strip()
    if env_dir:
        candidate = Path(env_dir).expanduser()
        if (candidate / "skills").is_dir():
            return candidate

    candidates = [
        script_dir,
        Path.cwd(),
    ]
    for candidate in candidates:
        if (candidate / "skills").is_dir():
            return candidate
    return None


def resolve_destinations(providers: List[str], *, include_codex_agents: bool = False) -> Dict[str, Path]:
    out: Dict[str, Path] = {}
    for provider in providers:
        if provider == "claude":
            base = Path.home() / ".claude" / "skills"
            out["claude"] = base
        elif provider == "codex":
            base = Path(os.environ.get("CODEX_HOME") or (Path.home() / ".codex")) / "skills"
            out["codex"] = base
            if include_codex_agents:
                agents = Path.home() / ".agents" / "skills"
                out["codex-agents"] = agents
        elif provider == "gemini":
            base = Path(os.environ.get("GEMINI_HOME") or (Path.home() / ".gemini")) / "skills"
            out["gemini"] = base
        elif provider == "droid":
            base = Path(os.environ.get("FACTORY_HOME") or (Path.home() / ".factory")) / "skills"
            out["droid"] = base
    return out


def _remove_path(path: Path) -> None:
    if not path.exists():
        return
    if path.is_symlink():
        path.unlink()
        return
    if os.name == "nt":
        # Prefer rmdir to remove junctions safely.
        try:
            subprocess.run(["cmd", "/c", "rmdir", str(path)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return
        except Exception:
            pass
    if path.is_dir():
        shutil.rmtree(path)
        return
    path.unlink(missing_ok=True)


def _create_link(src: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        cmd = ["cmd", "/c", "mklink", "/J", str(dest), str(src)]
        subprocess.run(cmd, check=True)
        return
    os.symlink(src, dest, target_is_directory=True)


def _copy_tree(src: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(src, dest)


def _iter_skill_dirs(skills_root: Path) -> List[Path]:
    if not skills_root.is_dir():
        return []
    out: List[Path] = []
    for entry in skills_root.iterdir():
        if entry.is_dir() and (entry / "SKILL.md").is_file():
            out.append(entry)
    return sorted(out, key=lambda p: p.name)


def _install_flat(skill_dirs: Iterable[Path], dest_root: Path, *, force: bool, copy_mode: bool) -> Tuple[int, int, int, str]:
    installed = 0
    skipped = 0
    errors = 0
    first_error = ""

    for skill_dir in skill_dirs:
        name = skill_dir.name
        target = dest_root / name
        if target.exists():
            if not force:
                skipped += 1
                continue
            _remove_path(target)
        try:
            if copy_mode:
                _copy_tree(skill_dir, target)
            else:
                _create_link(skill_dir, target)
            installed += 1
        except Exception as exc:
            errors += 1
            if not first_error:
                first_error = str(exc)
    return installed, skipped, errors, first_error


def _install_nested(skills_src: Path, dest_root: Path, *, force: bool, copy_mode: bool) -> Tuple[int, int, int, str]:
    installed = 0
    skipped = 0
    errors = 0
    first_error = ""

    dest = dest_root / "superpowers"
    if dest.exists():
        if not force:
            return 0, 1, 0, ""
        _remove_path(dest)
    try:
        if copy_mode:
            _copy_tree(skills_src, dest)
        else:
            _create_link(skills_src, dest)
        installed = 1
    except Exception as exc:
        errors = 1
        first_error = str(exc)
    return installed, skipped, errors, first_error


def install_superpowers(
    *,
    repo_dir: Path,
    providers: List[str],
    force: bool,
    copy_mode: bool,
    mode: str,
    include_codex_agents: bool = False,
) -> Dict[str, str]:
    skills_src = repo_dir / "skills"
    skill_dirs = _iter_skill_dirs(skills_src)
    results: Dict[str, str] = {}
    destinations = resolve_destinations(providers, include_codex_agents=include_codex_agents)

    for label, dest_root in destinations.items():
        dest_root.mkdir(parents=True, exist_ok=True)
        if mode == "nested":
            installed, skipped, errors, first_error = _install_nested(
                skills_src, dest_root, force=force, copy_mode=copy_mode
            )
        else:
            installed, skipped, errors, first_error = _install_flat(
                skill_dirs, dest_root, force=force, copy_mode=copy_mode
            )
        summary = f"{mode}: installed={installed} skipped={skipped} errors={errors}"
        if first_error:
            summary = f"{summary} ({first_error})"
        results[label] = summary

    return results


def update_repo(repo_dir: Path) -> Tuple[bool, str]:
    if not (repo_dir / ".git").exists():
        return False, f"Not a git repo: {repo_dir}"
    try:
        res = subprocess.run(["git", "-C", str(repo_dir), "pull", "--ff-only"], capture_output=True, text=True)
    except FileNotFoundError:
        return False, "git not found in PATH"
    if res.returncode != 0:
        msg = (res.stderr or res.stdout).strip()
        return False, msg or "git pull failed"
    return True, (res.stdout or "").strip()


def summarize_results(results: Dict[str, str]) -> str:
    lines = []
    for provider, msg in results.items():
        lines.append(f"{provider}: {msg}")
    return "\n".join(lines)


def list_skill_names(repo_dir: Path) -> List[str]:
    skills_root = repo_dir / "skills"
    return [item.name for item in _iter_skill_dirs(skills_root)]


def summarize_install_status(dest_root: Path, skill_names: Iterable[str]) -> str:
    if not dest_root.exists():
        return "missing"
    names = list(skill_names)
    total = len(names)
    flat_count = 0
    if total:
        for name in names:
            if (dest_root / name).exists():
                flat_count += 1
    nested = (dest_root / "superpowers").exists()
    return f"flat={flat_count}/{total}, nested={'yes' if nested else 'no'}"
