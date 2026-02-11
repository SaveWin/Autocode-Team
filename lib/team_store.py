from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

TASK_STATUSES = ("open", "claimed", "in_progress", "blocked", "done", "cancelled")


def _now_str() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def _sanitize_name(value: str) -> str:
    raw = (value or "").strip()
    if not raw:
        return "unknown"
    keep = []
    for ch in raw:
        if ch.isalnum() or ch in ("-", "_", "."):
            keep.append(ch)
        else:
            keep.append("_")
    return "".join(keep).strip("_") or "unknown"


def get_repo_root(start: Optional[Path] = None) -> Path:
    cur = (start or Path.cwd()).resolve()
    for candidate in [cur] + list(cur.parents):
        if (candidate / ".git").exists():
            return candidate
    return cur


def plans_dir(root: Path) -> Path:
    return root / "plans"


def dm_dir(root: Path) -> Path:
    return plans_dir(root) / "dm"


def tasks_path(root: Path) -> Path:
    return plans_dir(root) / "tasks.json"


def locks_path(root: Path) -> Path:
    return plans_dir(root) / "locks.json"


def broadcast_path(root: Path) -> Path:
    return plans_dir(root) / "broadcast.log"


def _read_json(path: Path, default: dict) -> dict:
    try:
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw)
        return data if isinstance(data, dict) else dict(default)
    except Exception:
        return dict(default)


def _atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    os.replace(tmp, path)


def ensure_team_layout(root: Path) -> Dict[str, bool]:
    plans = plans_dir(root)
    plans.mkdir(parents=True, exist_ok=True)
    dm = dm_dir(root)
    dm.mkdir(parents=True, exist_ok=True)

    created = {
        "tasks": False,
        "locks": False,
        "broadcast": False,
        "dm": True,
    }

    if not tasks_path(root).exists():
        save_tasks(root, {"version": 1, "tasks": []})
        created["tasks"] = True
    if not locks_path(root).exists():
        save_locks(root, {"version": 1, "locks": {}})
        created["locks"] = True
    if not broadcast_path(root).exists():
        broadcast_path(root).write_text("", encoding="utf-8")
        created["broadcast"] = True

    return created


def load_tasks(root: Path) -> dict:
    data = _read_json(tasks_path(root), {"version": 1, "tasks": []})
    if "version" not in data:
        data["version"] = 1
    tasks = data.get("tasks")
    if not isinstance(tasks, list):
        data["tasks"] = []
    return data


def save_tasks(root: Path, data: dict) -> None:
    payload = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    _atomic_write(tasks_path(root), payload)


def load_locks(root: Path) -> dict:
    data = _read_json(locks_path(root), {"version": 1, "locks": {}})
    if "version" not in data:
        data["version"] = 1
    locks = data.get("locks")
    if not isinstance(locks, dict):
        data["locks"] = {}
    return data


def save_locks(root: Path, data: dict) -> None:
    payload = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    _atomic_write(locks_path(root), payload)


def normalize_repo_path(value: str, root: Path) -> str:
    raw = (value or "").strip()
    if not raw:
        return ""
    try:
        path = Path(raw)
        if not path.is_absolute():
            path = (root / path).resolve()
        else:
            path = path.resolve()
    except Exception:
        return raw
    try:
        rel = path.relative_to(root)
        return rel.as_posix()
    except Exception:
        return str(path)


def normalize_files(values: Iterable[str], root: Path) -> List[str]:
    out: List[str] = []
    for value in values:
        normalized = normalize_repo_path(value, root)
        if normalized and normalized not in out:
            out.append(normalized)
    return out


def append_broadcast(root: Path, sender: str, message: str) -> None:
    line = f"{_now_str()} | {_sanitize_name(sender)} | {message.strip()}\n"
    broadcast_path(root).parent.mkdir(parents=True, exist_ok=True)
    with broadcast_path(root).open("a", encoding="utf-8") as handle:
        handle.write(line)


def append_dm(root: Path, sender: str, receiver: str, message: str) -> Path:
    sender_safe = _sanitize_name(sender)
    receiver_safe = _sanitize_name(receiver)
    path = dm_dir(root) / f"{sender_safe}__{receiver_safe}.log"
    line = f"{_now_str()} | {sender_safe} -> {receiver_safe} | {message.strip()}\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(line)
    return path
