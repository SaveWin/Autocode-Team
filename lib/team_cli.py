from __future__ import annotations

import argparse
import json
import os
import random
import re
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from team_store import (
    TASK_STATUSES,
    append_broadcast,
    append_dm,
    ensure_team_layout,
    get_repo_root,
    load_locks,
    load_tasks,
    normalize_files,
    normalize_repo_path,
    save_locks,
    save_tasks,
)
from pane_registry import get_provider_entry, load_registry_by_project_id
from project_id import compute_ccb_project_id
from provider_instance import normalize_instance, parse_provider_token
from terminal import get_backend, get_backend_for_session, get_shell_type

CLI_CMD = (os.environ.get("CCB_CLI_CMD") or "act").strip() or "act"
TEAM_PROG = f"{CLI_CMD} team"


def _now_str() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def _default_actor() -> str:
    for key in ("CCB_AGENT", "USER", "USERNAME", "GIT_AUTHOR_NAME"):
        value = (os.environ.get(key) or "").strip()
        if value:
            return value
    return ""


def _parse_csv(value: str) -> List[str]:
    if not value:
        return []
    return [part.strip() for part in value.split(",") if part.strip()]


def _ascii_protocol_text(value: str, *, fallback: str = "", max_len: int = 120) -> str:
    raw = " ".join(str(value or "").strip().split())
    if not raw:
        return fallback
    ascii_text = raw.encode("ascii", "ignore").decode("ascii")
    ascii_text = re.sub(r"[^A-Za-z0-9 _./:#\\-]+", " ", ascii_text)
    ascii_text = " ".join(ascii_text.split()).strip()
    if not ascii_text:
        return fallback
    if max_len > 3 and len(ascii_text) > max_len:
        ascii_text = ascii_text[: max_len - 3].rstrip() + "..."
    return ascii_text


def _new_task_id(existing: List[dict]) -> str:
    base = time.strftime("T%Y%m%d-%H%M%S")
    existing_ids = {str(t.get("id") or "") for t in existing}
    for _ in range(50):
        suffix = f"{random.randint(100, 999)}"
        candidate = f"{base}-{suffix}"
        if candidate not in existing_ids:
            return candidate
    return f"{base}-{random.randint(1000, 9999)}"


def _find_task(tasks: List[dict], task_id: str) -> Optional[dict]:
    for task in tasks:
        if str(task.get("id") or "") == task_id:
            return task
    return None


def _status_order(status: str) -> int:
    try:
        return TASK_STATUSES.index(status)
    except ValueError:
        return len(TASK_STATUSES)


def _print_task(task: dict) -> None:
    files = task.get("files") or []
    files_text = ", ".join(files) if files else "-"
    deps = task.get("deps") or []
    deps_text = ", ".join(deps) if deps else "-"
    owner = task.get("owner") or "-"
    print(f"{task.get('id')} | {task.get('status')} | {owner} | {task.get('title')} | files={files_text} | deps={deps_text}")


def _require_owner(value: Optional[str]) -> str:
    owner = (value or "").strip() or _default_actor()
    if not owner:
        raise ValueError("Missing owner. Use --owner or set CCB_AGENT/USER.")
    return owner


def _run_cmd(cmd: List[str], cwd: Path) -> tuple[int, str, str]:
    try:
        res = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True)
        return res.returncode, res.stdout.strip(), res.stderr.strip()
    except FileNotFoundError:
        return 127, "", f"Command not found: {cmd[0]}"
    except Exception as exc:
        return 1, "", str(exc)


def _ensure_git_repo(root: Path) -> tuple[bool, bool, str]:
    """
    Ensure `root` is a git repository.

    Returns: (ok, created, message)
    """
    git_dir = root / ".git"
    if git_dir.exists():
        return True, False, ""

    if not shutil.which("git"):
        return False, False, "git not found in PATH."

    code, out, err = _run_cmd(["git", "init"], root)
    if code != 0:
        detail = err or out or "git init failed"
        return False, False, f"Failed to initialize git repository at {root}: {detail}"

    if not git_dir.exists():
        return False, False, f"git init completed but .git not found at {git_dir}"

    return True, True, ""


def _quote_arg(arg: str, shell_type: str) -> str:
    text = str(arg)
    if shell_type == "powershell":
        escaped = text.replace('"', '`"')
        return f'"{escaped}"'
    return shlex.quote(text)


def _build_shell_cmd(args: List[str]) -> str:
    shell_type = get_shell_type()
    quoted = [_quote_arg(arg, shell_type) for arg in args]
    cmd = " ".join(quoted)
    if shell_type == "powershell":
        return f"& {cmd}"
    return cmd


def _build_ccb_cmd(ccb_path: Path, provider_token: str, *, auto: bool, resume: bool) -> str:
    args = [sys.executable, str(ccb_path), provider_token]
    if resume:
        args.append("--resume")
    if auto:
        args.append("--auto")
    return _build_shell_cmd(args)


def _ask_cmd_args(root: Path, provider_token: str, *, message: str) -> List[str]:
    ask_cmd = shutil.which("ask")
    if ask_cmd:
        return [ask_cmd, provider_token, "--notify", "--foreground", "--no-wrap", message]
    ask_path = root / "bin" / "ask"
    if ask_path.exists():
        return [sys.executable, str(ask_path), provider_token, "--notify", "--foreground", "--no-wrap", message]
    raise FileNotFoundError("ask entrypoint not found.")


def _is_related_work_dir(root: Path, work_dir: str) -> bool:
    raw = (work_dir or "").strip()
    if not raw:
        return False
    try:
        root_resolved = root.resolve()
    except Exception:
        root_resolved = root
    try:
        work_resolved = Path(raw).resolve()
    except Exception:
        return False
    return (
        work_resolved == root_resolved
        or root_resolved in work_resolved.parents
        or work_resolved in root_resolved.parents
    )


def _updated_at_from_record(record: Dict[str, Any], path: Path) -> int:
    value = record.get("updated_at")
    if isinstance(value, (int, float)):
        return int(value)
    if isinstance(value, str) and value.strip().isdigit():
        try:
            return int(value.strip())
        except ValueError:
            pass
    try:
        return int(path.stat().st_mtime)
    except Exception:
        return 0


def _find_live_provider_entry_near_root(root: Path, provider_token: str) -> tuple[Optional[dict], Optional[dict]]:
    # 1) Strict project match (same root project id).
    try:
        project_id = compute_ccb_project_id(root)
        record = load_registry_by_project_id(project_id, provider_token)
        if record:
            entry = get_provider_entry(record, provider_token)
            if isinstance(entry, dict):
                return record, dict(entry)
    except Exception:
        pass

    # 2) Fallback: scan alive provider panes under root/worktrees.
    run_dir = Path.home() / ".ccb" / "run"
    if not run_dir.exists():
        return None, None

    best_record: Optional[dict] = None
    best_entry: Optional[dict] = None
    best_ts = -1

    for path in run_dir.glob("ccb-session-*.json"):
        try:
            raw = path.read_text(encoding="utf-8")
            record = json.loads(raw)
        except Exception:
            continue
        if not isinstance(record, dict):
            continue
        if not _is_related_work_dir(root, str(record.get("work_dir") or "")):
            continue

        entry = get_provider_entry(record, provider_token)
        if not isinstance(entry, dict):
            continue

        backend = None
        try:
            backend = get_backend_for_session(record)
        except Exception:
            backend = None
        if not backend:
            continue

        pane_id = str(entry.get("pane_id") or "").strip()
        if (not pane_id) and str(entry.get("pane_title_marker") or "").strip():
            resolver = getattr(backend, "find_pane_by_title_marker", None)
            if callable(resolver):
                try:
                    pane_id = str(resolver(str(entry.get("pane_title_marker"))) or "").strip()
                except Exception:
                    pane_id = ""
        if not pane_id:
            continue
        try:
            if not backend.is_alive(pane_id):
                continue
        except Exception:
            continue

        ts = _updated_at_from_record(record, path)
        if ts > best_ts:
            best_ts = ts
            best_record = record
            best_entry = dict(entry)
            best_entry["pane_id"] = pane_id

    return best_record, best_entry


def _deliver_team_dm_via_pane(root: Path, *, sender: str, to_token: str, message: str) -> tuple[bool, str]:
    record, entry = _find_live_provider_entry_near_root(root, to_token)
    if not record or not isinstance(entry, dict):
        return False, f"Pane delivery unavailable for {to_token}: no live pane found."

    pane_id = str(entry.get("pane_id") or "").strip()
    if not pane_id:
        return False, f"Pane delivery unavailable for {to_token}: missing pane id."

    backend = None
    try:
        backend = get_backend_for_session(record)
    except Exception:
        backend = None
    if not backend:
        backend = get_backend()
    if not backend:
        return False, f"Pane delivery unavailable for {to_token}: terminal backend not available."

    content = f"[TEAM DM] from {sender}: {message}"
    try:
        backend.send_text(pane_id, content)
    except Exception as exc:
        return False, f"Pane delivery failed for {to_token}: {exc}"
    return True, f"Pane delivered to {to_token} (pane={pane_id})."


def _deliver_team_dm(root: Path, *, sender: str, to_token: str, message: str) -> tuple[bool, str]:
    pane_ok, pane_info = _deliver_team_dm_via_pane(root, sender=sender, to_token=to_token, message=message)
    if pane_ok:
        return True, pane_info

    content = f"[TEAM DM] from {sender}: {message}"
    try:
        cmd = _ask_cmd_args(root, to_token, message=content)
    except FileNotFoundError as exc:
        return False, f"{pane_info} Fallback ask unavailable: {exc}"
    try:
        res = subprocess.run(
            cmd,
            cwd=str(root),
            capture_output=True,
            text=True,
            timeout=20,
        )
    except Exception as exc:
        return False, f"{pane_info} Fallback ask delivery failed: {exc}"
    if res.returncode == 0:
        return True, f"{pane_info} Fallback ask delivered to {to_token}."
    detail = (res.stderr or res.stdout or "").strip() or f"exit {res.returncode}"
    return False, f"{pane_info} Fallback ask failed for {to_token}: {detail}"


def _is_auto_ack_message(message: str) -> bool:
    return (message or "").strip().startswith("[AUTO-ACK]")


def _normalize_provider_token(value: str) -> tuple[bool, str]:
    base, inst = parse_provider_token(value, allow_unknown=False)
    if not base:
        return False, ""
    return True, f"{base}:{normalize_instance(inst)}"


def _build_ack_message(original_message: str) -> str:
    compact = _ascii_protocol_text(original_message, fallback="message", max_len=120)
    return f"[AUTO-ACK] received: {compact}"


def _emit_transport_ack(
    root: Path,
    *,
    from_token: str,
    to_value: str,
    original_message: str,
    deliver_live: bool,
) -> tuple[bool, str]:
    ack_message = _build_ack_message(original_message)
    ack_path = append_dm(root, from_token, to_value, ack_message)

    ok_sender, sender_token = _normalize_provider_token(to_value)
    if (not deliver_live) or (not ok_sender):
        return True, f"ACK logged: {ack_path}"

    ok, info = _deliver_team_dm(root, sender=from_token, to_token=sender_token, message=ack_message)
    if ok:
        return True, f"ACK logged: {ack_path}; {info}"
    return False, f"ACK logged: {ack_path}; {info}"


def _provider_cmd_args(root: Path, provider_token: str, *, auto: bool, resume: bool) -> List[str]:
    extra: List[str] = []
    if resume:
        extra.append("--resume")
    if auto:
        extra.append("--auto")
    ccb_cmd = shutil.which("ccb")
    if ccb_cmd:
        return [ccb_cmd, provider_token, *extra]
    ccb_path = root / "ccb"
    if ccb_path.exists():
        return [sys.executable, str(ccb_path), provider_token, *extra]
    raise FileNotFoundError("ccb entrypoint not found.")


def _ensure_project_anchor(work_dir: Path) -> tuple[bool, bool, str]:
    """
    Ensure `work_dir/.ccb` exists.

    Returns: (ok, created, message)
    """
    anchor = work_dir / ".ccb"
    if anchor.exists():
        if anchor.is_dir():
            return True, False, ""
        return False, False, f"Project config path exists but is not a directory: {anchor}"
    try:
        anchor.mkdir(parents=True, exist_ok=True)
        return True, True, ""
    except Exception as exc:
        return False, False, f"Failed to initialize project config at {anchor}: {exc}"


def _is_git_repo(root: Path) -> bool:
    return (root / ".git").exists()


def _git_check_ignore(root: Path, rel_path: str) -> bool:
    code, _out, _err = _run_cmd(["git", "check-ignore", "-q", rel_path], root)
    return code == 0


def _ensure_ignored(root: Path, rel_path: str, *, auto_ignore: bool) -> tuple[bool, str]:
    if _git_check_ignore(root, rel_path):
        return True, ""
    if not auto_ignore:
        return False, f"Path not ignored by git: {rel_path}"
    gitignore = root / ".gitignore"
    line = rel_path if rel_path.endswith("/") else f"{rel_path}/"
    existing = ""
    if gitignore.exists():
        existing = gitignore.read_text(encoding="utf-8", errors="ignore")
        if re.search(rf"^{re.escape(line)}$", existing, re.M):
            return True, ""
    with gitignore.open("a", encoding="utf-8") as handle:
        if existing and not existing.endswith("\n"):
            handle.write("\n")
        handle.write(line + "\n")
    return True, "Added to .gitignore"


def _select_worktree_root(root: Path, requested: Optional[str]) -> tuple[Optional[Path], str]:
    if requested:
        return (Path(requested).expanduser(), "")

    preferred = [".worktrees", "worktrees"]
    for name in preferred:
        candidate = root / name
        if candidate.is_dir():
            return candidate, ""

    claude_file = root / "CLAUDE.md"
    if claude_file.exists():
        text = claude_file.read_text(encoding="utf-8", errors="ignore")
        for line in text.splitlines():
            if "worktree" in line.lower():
                parts = re.split(r"[:=]\s*", line.strip(), maxsplit=1)
                if len(parts) == 2:
                    val = parts[1].strip()
                    if val:
                        return (Path(val).expanduser(), "from CLAUDE.md")

    return None, "No worktree directory found. Use --dir to specify."


def _detect_setup_commands(worktree: Path) -> List[List[str]]:
    cmds: List[List[str]] = []
    if (worktree / "package.json").exists():
        cmds.append(["npm", "install"])
    if (worktree / "Cargo.toml").exists():
        cmds.append(["cargo", "build"])
    if (worktree / "requirements.txt").exists():
        cmds.append([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
    if (worktree / "pyproject.toml").exists():
        cmds.append(["poetry", "install"])
    if (worktree / "go.mod").exists():
        cmds.append(["go", "mod", "download"])
    return cmds


def _detect_test_command(worktree: Path) -> Optional[List[str]]:
    if (worktree / "package.json").exists():
        return ["npm", "test"]
    if (worktree / "Cargo.toml").exists():
        return ["cargo", "test"]
    if (worktree / "pyproject.toml").exists() or (worktree / "requirements.txt").exists():
        return ["pytest"]
    if (worktree / "go.mod").exists():
        return ["go", "test", "./..."]
    return None


def _sanitize_slug(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", value.strip().lower()).strip("-")
    return slug or "plan"


def _collect_conflicts(tasks: List[dict], target: dict) -> List[dict]:
    target_files = set(target.get("files") or [])
    if not target_files:
        return []
    conflicts = []
    for task in tasks:
        if task is target:
            continue
        status = str(task.get("status") or "")
        if status not in ("claimed", "in_progress"):
            continue
        files = set(task.get("files") or [])
        overlap = sorted(target_files & files)
        if overlap:
            conflicts.append({
                "id": task.get("id"),
                "owner": task.get("owner") or "-",
                "status": status,
                "overlap": overlap,
            })
    return conflicts


def _task_stats(tasks: List[dict]) -> dict:
    stats = {
        "open": 0,
        "claimed": 0,
        "in_progress": 0,
        "blocked": 0,
        "done": 0,
        "cancelled": 0,
        "total": 0,
    }
    for task in tasks:
        status = str(task.get("status") or "open")
        if status not in stats:
            status = "open"
        stats[status] += 1
        stats["total"] += 1
    return stats


def _recommend_team(tasks: List[dict]) -> dict:
    open_tasks = [t for t in tasks if str(t.get("status") or "open") not in ("done", "cancelled")]
    risk_weight = {"low": 0.5, "medium": 1.0, "high": 1.5}
    score = 0.0
    file_count = 0
    risk_count = {"low": 0, "medium": 0, "high": 0}

    for task in open_tasks:
        score += 1.0
        files = task.get("files") or []
        file_count += len(files)
        score += min(len(files), 10) * 0.2
        risk = str(task.get("risk") or "low")
        if risk not in risk_weight:
            risk = "low"
        score += risk_weight[risk]
        risk_count[risk] += 1
        deps = task.get("deps") or []
        score += min(len(deps), 5) * 0.2

    if not open_tasks:
        recommended = 1
    else:
        recommended = int(round(score / 3.0)) + 1
        if risk_count["high"] >= 2:
            recommended += 1
        if file_count >= 15:
            recommended += 1
        recommended = max(1, min(6, recommended))

    roles = []
    if recommended == 1:
        roles = ["实现"]
    elif recommended == 2:
        roles = ["实现", "评审"]
    elif recommended == 3:
        roles = ["实现", "评审", "测试"]
    elif recommended == 4:
        roles = ["架构", "实现", "测试", "评审"]
    else:
        roles = ["架构", "实现", "测试", "评审", "文档/发布"]

    return {
        "recommended": recommended,
        "roles": roles,
        "open_tasks": len(open_tasks),
        "file_count": file_count,
        "risk_count": risk_count,
        "score": round(score, 2),
    }


def _cmd_init(root: Path) -> int:
    created = ensure_team_layout(root)
    print(f"Team workspace: {root / 'plans'}")
    print(f"Created tasks.json: {created['tasks']}")
    print(f"Created locks.json: {created['locks']}")
    print(f"Created broadcast.log: {created['broadcast']}")
    print("DM directory ready.")
    return 0


def _cmd_task_add(root: Path, args: argparse.Namespace) -> int:
    data = load_tasks(root)
    tasks = data["tasks"]
    owner = (args.owner or "").strip()
    status = (args.status or "open").strip()
    if status not in TASK_STATUSES:
        print(f"Invalid status: {status}", file=sys.stderr)
        return 2

    task_id = _new_task_id(tasks)
    files = normalize_files(_parse_csv(args.files or ""), root)
    deps = _parse_csv(args.deps or "")
    task = {
        "id": task_id,
        "title": args.title.strip(),
        "desc": (args.desc or "").strip(),
        "files": files,
        "risk": (args.risk or "low").strip(),
        "deps": deps,
        "owner": owner,
        "status": status,
        "created_at": _now_str(),
        "updated_at": _now_str(),
    }
    tasks.append(task)
    save_tasks(root, data)
    _print_task(task)
    return 0


def _cmd_task_list(root: Path, args: argparse.Namespace) -> int:
    data = load_tasks(root)
    tasks = data["tasks"]
    status_filter = (args.status or "").strip()
    owner_filter = (args.owner or "").strip()

    if args.sort == "status":
        tasks = sorted(tasks, key=lambda t: _status_order(str(t.get("status") or "")))
    elif args.sort == "owner":
        tasks = sorted(tasks, key=lambda t: str(t.get("owner") or ""))

    for task in tasks:
        status = str(task.get("status") or "open")
        owner = str(task.get("owner") or "")
        if status_filter and status != status_filter:
            continue
        if owner_filter and owner != owner_filter:
            continue
        _print_task(task)

    stats = _task_stats(tasks)
    print(f"Total={stats['total']} open={stats['open']} claimed={stats['claimed']} in_progress={stats['in_progress']} blocked={stats['blocked']} done={stats['done']}")
    return 0


def _cmd_task_show(root: Path, args: argparse.Namespace) -> int:
    data = load_tasks(root)
    task = _find_task(data["tasks"], args.task_id)
    if not task:
        print(f"Task not found: {args.task_id}", file=sys.stderr)
        return 2
    print(f"id: {task.get('id')}")
    print(f"title: {task.get('title')}")
    print(f"status: {task.get('status')}")
    print(f"owner: {task.get('owner') or '-'}")
    print(f"risk: {task.get('risk')}")
    print(f"files: {', '.join(task.get('files') or []) or '-'}")
    print(f"deps: {', '.join(task.get('deps') or []) or '-'}")
    print(f"created_at: {task.get('created_at')}")
    print(f"updated_at: {task.get('updated_at')}")
    desc = (task.get("desc") or "").strip()
    if desc:
        print(f"desc: {desc}")
    return 0


def _cmd_task_claim(root: Path, args: argparse.Namespace) -> int:
    data = load_tasks(root)
    tasks = data["tasks"]
    task = _find_task(tasks, args.task_id)
    if not task:
        print(f"Task not found: {args.task_id}", file=sys.stderr)
        return 2

    owner = _require_owner(args.owner)

    conflicts = _collect_conflicts(tasks, task)
    if conflicts and not args.force:
        print("Conflicts detected with other claimed tasks:", file=sys.stderr)
        for item in conflicts:
            overlap = ", ".join(item["overlap"])
            print(f"- {item['id']} owner={item['owner']} status={item['status']} overlap={overlap}", file=sys.stderr)
        print("Use --force to claim anyway.", file=sys.stderr)
        return 2

    locks = load_locks(root)["locks"]
    for path in task.get("files") or []:
        info = locks.get(path)
        if info and info.get("owner") and info.get("owner") != owner and not args.force:
            print(f"File locked by {info.get('owner')}: {path}", file=sys.stderr)
            print("Use --force to claim anyway.", file=sys.stderr)
            return 2

    task["owner"] = owner
    if str(task.get("status") or "open") in ("open", "blocked"):
        task["status"] = "claimed"
    task["updated_at"] = _now_str()
    save_tasks(root, data)
    _print_task(task)
    return 0


def _cmd_task_set(root: Path, args: argparse.Namespace) -> int:
    data = load_tasks(root)
    tasks = data["tasks"]
    task = _find_task(tasks, args.task_id)
    if not task:
        print(f"Task not found: {args.task_id}", file=sys.stderr)
        return 2

    if args.status:
        status = args.status.strip()
        if status not in TASK_STATUSES:
            print(f"Invalid status: {status}", file=sys.stderr)
            return 2
        task["status"] = status

    if args.owner is not None:
        task["owner"] = args.owner.strip()

    task["updated_at"] = _now_str()
    save_tasks(root, data)
    _print_task(task)
    return 0


def _cmd_msg_broadcast(root: Path, args: argparse.Namespace) -> int:
    sender = _require_owner(args.sender)
    append_broadcast(root, sender, args.message)
    print("Broadcast sent.")
    return 0


def _cmd_msg_dm(root: Path, args: argparse.Namespace) -> int:
    sender = _require_owner(args.sender)
    path = append_dm(root, sender, args.to, args.message)
    if args.deliver:
        base, inst = parse_provider_token(args.to, allow_unknown=False)
        if not base:
            print(f"DM written to {path} (live delivery skipped: recipient is not provider:instance)")
            return 0
        to_token = f"{base}:{normalize_instance(inst)}"
        ok, info = _deliver_team_dm(root, sender=sender, to_token=to_token, message=args.message)
        if ok:
            ack_info = ""
            if getattr(args, "ack", True) and (not _is_auto_ack_message(args.message)):
                ack_ok, ack_detail = _emit_transport_ack(
                    root,
                    from_token=to_token,
                    to_value=sender,
                    original_message=args.message,
                    deliver_live=bool(args.deliver),
                )
                ack_info = f"; {ack_detail}"
                if not ack_ok:
                    print(f"DM written to {path}; {info}{ack_info}", file=sys.stderr)
                    return 2
            print(f"DM written to {path}; {info}{ack_info}")
            return 0
        print(f"DM written to {path}; {info}", file=sys.stderr)
        return 2
    print(f"DM written to {path}")
    return 0


def _cmd_lock(root: Path, args: argparse.Namespace) -> int:
    owner = _require_owner(args.owner)
    target = normalize_repo_path(args.path, root)
    if not target:
        print("Invalid path", file=sys.stderr)
        return 2

    data = load_locks(root)
    locks = data["locks"]
    existing = locks.get(target)
    if existing and existing.get("owner") != owner and not args.force:
        print(f"Already locked by {existing.get('owner')}: {target}", file=sys.stderr)
        return 2

    locks[target] = {
        "owner": owner,
        "task_id": (args.task_id or "").strip(),
        "locked_at": _now_str(),
    }
    save_locks(root, data)
    print(f"Locked: {target} (owner={owner})")
    return 0


def _cmd_unlock(root: Path, args: argparse.Namespace) -> int:
    owner = _require_owner(args.owner)
    target = normalize_repo_path(args.path, root)
    if not target:
        print("Invalid path", file=sys.stderr)
        return 2

    data = load_locks(root)
    locks = data["locks"]
    existing = locks.get(target)
    if not existing:
        print(f"Not locked: {target}")
        return 0
    if existing.get("owner") != owner and not args.force:
        print(f"Lock owned by {existing.get('owner')}, not {owner}", file=sys.stderr)
        return 2

    locks.pop(target, None)
    save_locks(root, data)
    print(f"Unlocked: {target}")
    return 0


def _cmd_locks(root: Path, _args: argparse.Namespace) -> int:
    data = load_locks(root)
    locks = data["locks"]
    if not locks:
        print("No locks.")
        return 0
    for path, info in locks.items():
        print(f"{path} | owner={info.get('owner')} | task={info.get('task_id') or '-'} | at={info.get('locked_at')}")
    return 0


def _cmd_recommend(root: Path, _args: argparse.Namespace) -> int:
    data = load_tasks(root)
    tasks = data["tasks"]
    rec = _recommend_team(tasks)
    print("Team Recommendation")
    print(f"Open tasks: {rec['open_tasks']}")
    print(f"Files referenced: {rec['file_count']}")
    print(f"Risk: high={rec['risk_count']['high']} medium={rec['risk_count']['medium']} low={rec['risk_count']['low']}")
    print(f"Complexity score: {rec['score']}")
    print(f"Recommended size: {rec['recommended']}")
    print(f"Suggested roles: {', '.join(rec['roles'])}")
    return 0


def _create_worktree(
    root: Path,
    args: argparse.Namespace,
    *,
    reuse_existing_target: bool = False,
) -> tuple[Optional[Path], int, str]:
    if not _is_git_repo(root):
        return None, 2, "Not a git repository."

    worktree_root, reason = _select_worktree_root(root, args.dir)
    if not worktree_root:
        return None, 2, reason

    worktree_root = worktree_root if worktree_root.is_absolute() else (root / worktree_root)
    rel_root = worktree_root
    is_local = False
    try:
        rel_root = worktree_root.relative_to(root)
        is_local = True
    except Exception:
        is_local = False

    if is_local:
        ok, msg = _ensure_ignored(root, str(rel_root).replace("\\", "/"), auto_ignore=args.auto_ignore)
        if not ok:
            return None, 2, msg or "Worktree dir not ignored by git."

    branch = args.branch.strip()
    if not branch:
        return None, 2, "Branch name required."

    target = worktree_root / branch
    if target.exists():
        if reuse_existing_target:
            if (target / ".git").exists():
                return target, 0, ""
            return None, 2, f"Target already exists but is not a git worktree: {target}"
        return None, 2, f"Target already exists: {target}"

    worktree_root.mkdir(parents=True, exist_ok=True)
    cmd = ["git", "worktree", "add", str(target)]
    if args.existing:
        cmd.append(branch)
    else:
        cmd.extend(["-b", branch])

    code, out, err = _run_cmd(cmd, root)
    if code != 0:
        return None, code or 2, err or out or "git worktree add failed"

    if args.setup:
        setup_cmds = _detect_setup_commands(target)
        for scmd in setup_cmds:
            scode, _sout, serr = _run_cmd(scmd, target)
            if scode != 0:
                return None, scode or 2, serr or "Setup command failed"

    test_cmd = None
    if args.test_cmd:
        test_cmd = shlex.split(args.test_cmd)
    elif args.run_tests:
        test_cmd = _detect_test_command(target)

    if test_cmd:
        tcode, _tout, terr = _run_cmd(test_cmd, target)
        if tcode != 0:
            return None, tcode or 2, terr or "Tests failed"

    return target, 0, ""


def _cmd_worktree(root: Path, args: argparse.Namespace) -> int:
    target, code, msg = _create_worktree(root, args)
    if code != 0:
        print(msg, file=sys.stderr)
        if "worktree" in (msg or "").lower():
            print("Options: --dir .worktrees | --dir worktrees | --dir <path>", file=sys.stderr)
        if "ignored" in (msg or "").lower():
            print("Use --auto-ignore to add it to .gitignore.", file=sys.stderr)
        return code
    print(f"Worktree created: {target}")
    return 0


def _cmd_spawn(root: Path, args: argparse.Namespace) -> int:
    ensure_team_layout(root)

    target = (args.target or "").strip().lower() or "codex"
    base, inst = parse_provider_token(target, allow_unknown=False)
    if not base:
        print(f"Unknown provider: {target}", file=sys.stderr)
        return 2

    if args.instance:
        inst = normalize_instance(args.instance)
    inst = normalize_instance(inst)
    provider_token = f"{base}:{inst}"

    work_dir = root
    if not args.no_worktree:
        branch = (args.branch or f"agent/{base}-{inst}").strip()
        worktree_args = argparse.Namespace(
            branch=branch,
            dir=args.dir,
            existing=args.existing,
            auto_ignore=args.auto_ignore,
            setup=args.setup,
            run_tests=args.run_tests,
            test_cmd=args.test_cmd,
        )
        target_path, code, msg = _create_worktree(
            root,
            worktree_args,
            reuse_existing_target=True,
        )
        if code != 0 or not target_path:
            print(msg, file=sys.stderr)
            if "worktree" in (msg or "").lower():
                print("Options: --dir .worktrees | --dir worktrees | --dir <path>", file=sys.stderr)
            if "ignored" in (msg or "").lower():
                print("Use --auto-ignore to add it to .gitignore.", file=sys.stderr)
            return code or 2
        print(f"Worktree created: {target_path}")
        work_dir = target_path

    ok, created_anchor, anchor_msg = _ensure_project_anchor(work_dir)
    if not ok:
        print(anchor_msg, file=sys.stderr)
        return 2
    if created_anchor:
        print(f"Initialized project config: {work_dir / '.ccb'}")

    backend = get_backend()
    if not backend:
        print("No terminal backend detected. Run inside tmux or WezTerm.", file=sys.stderr)
        return 2

    try:
        spawn_args = _provider_cmd_args(root, provider_token, auto=args.auto, resume=args.resume)
    except FileNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    cmd = _build_shell_cmd(spawn_args)

    try:
        pane_id = backend.create_pane(
            cmd,
            str(work_dir),
            direction=args.direction,
            percent=int(args.percent),
        )
    except Exception as exc:
        print(f"Failed to spawn pane: {exc}", file=sys.stderr)
        return 2

    print(f"Spawned {provider_token} in pane {pane_id} (cwd={work_dir})")
    if (not args.current_lead) or inst == "lead":
        return 0

    lead_token = f"{base}:lead"
    try:
        lead_args = _provider_cmd_args(root, lead_token, auto=args.auto, resume=args.resume)
    except FileNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    print(f"Starting {lead_token} in current pane...")
    try:
        return int(subprocess.call(lead_args, cwd=str(root)))
    except Exception as exc:
        print(f"Failed to start {lead_token} in current pane: {exc}", file=sys.stderr)
        return 2


def _ready_open_tasks(tasks: List[dict]) -> List[dict]:
    done_ids = {str(t.get("id") or "") for t in tasks if str(t.get("status") or "") in ("done", "cancelled")}
    ready: List[dict] = []
    for task in tasks:
        status = str(task.get("status") or "open")
        if status != "open":
            continue
        owner = str(task.get("owner") or "").strip()
        if owner:
            continue
        deps = task.get("deps") or []
        if all(str(dep) in done_ids for dep in deps):
            ready.append(task)
    return ready


def _make_spawn_args_from_auto(args: argparse.Namespace, target: str) -> argparse.Namespace:
    base, inst = parse_provider_token(target, allow_unknown=False)
    branch = f"{args.branch_prefix}/{base}-{inst}" if base else f"{args.branch_prefix}/{target.replace(':', '-')}"
    return argparse.Namespace(
        target=target,
        instance="",
        no_worktree=args.no_worktree,
        branch=branch,
        dir=args.dir,
        existing=args.existing,
        auto_ignore=args.auto_ignore,
        setup=args.setup,
        run_tests=args.run_tests,
        test_cmd=args.test_cmd,
        direction=args.direction,
        percent=args.percent,
        resume=args.resume,
        auto=args.auto,
        current_lead=False,
    )


def _goal_titles(goal: str) -> List[str]:
    raw = (goal or "").strip()
    if not raw:
        return []
    parts = [p.strip(" -\t") for p in re.split(r"[,\uFF0C;\uFF1B.\u3002\n]+", raw) if p.strip()]
    out: List[str] = []
    for part in parts:
        if len(part) < 2:
            continue
        safe = _ascii_protocol_text(part, fallback=f"Goal item {len(out) + 1}", max_len=72)
        if safe not in out:
            out.append(safe)
    return out


def _bootstrap_tasks_from_goal(data: dict, goal: str, *, limit: int) -> List[dict]:
    tasks = data["tasks"]
    titles = _goal_titles(goal)
    defaults = [
        "Requirement breakdown and solution outline",
        "Core implementation",
        "Tests and regression checks",
        "Docs and delivery notes",
    ]
    selected: List[str] = []
    for title in titles:
        selected.append(title)
        if len(selected) >= limit:
            break
    if len(selected) < limit:
        for item in defaults:
            if item in selected:
                continue
            selected.append(item)
            if len(selected) >= limit:
                break

    now = _now_str()
    created: List[dict] = []
    goal_hint = _ascii_protocol_text(goal, fallback="user goal", max_len=120)
    for idx, title in enumerate(selected):
        task = {
            "id": _new_task_id(tasks),
            "title": title,
            "desc": f"Auto-generated from goal: {goal_hint}".strip(),
            "files": [],
            "risk": "medium" if idx == 0 else "low",
            "deps": [],
            "owner": "",
            "status": "open",
            "created_at": now,
            "updated_at": now,
        }
        tasks.append(task)
        created.append(task)
    return created


def _cmd_auto(root: Path, args: argparse.Namespace) -> int:
    ensure_team_layout(root)

    provider_raw = (args.provider or "").strip().lower() or "codex"
    base, parsed_inst = parse_provider_token(provider_raw, allow_unknown=False)
    if not base:
        print(f"Unknown provider: {provider_raw}", file=sys.stderr)
        return 2

    lead_inst = normalize_instance(args.lead_instance or parsed_inst or "lead")
    lead_token = f"{base}:{lead_inst}"
    max_workers = max(1, int(args.max_workers))

    data = load_tasks(root)
    tasks = data["tasks"]
    ready = _ready_open_tasks(tasks)
    if not ready and (args.goal or "").strip():
        created = _bootstrap_tasks_from_goal(data, args.goal, limit=max_workers)
        if created:
            print(f"Auto-generated {len(created)} tasks from goal.")
            ready = _ready_open_tasks(tasks)
    if not ready:
        print("No ready open tasks to assign. Add tasks or pass --goal.")
        return 0

    picked = ready[:max_workers]
    now = _now_str()
    worker_targets: List[str] = []

    for idx, task in enumerate(picked, 1):
        worker_token = f"{base}:worker{idx}"
        task["owner"] = worker_token
        task["status"] = "claimed"
        task["updated_at"] = now
        worker_targets.append(worker_token)

    save_tasks(root, data)

    failures: List[str] = []

    def _spawn_target(target: str) -> None:
        rc = _cmd_spawn(root, _make_spawn_args_from_auto(args, target))
        if rc != 0:
            failures.append(f"spawn failed: {target} (code={rc})")

    def _send_brief(target: str, message: str) -> None:
        if not args.deliver:
            return
        ok, info = _deliver_team_dm(root, sender=lead_token, to_token=target, message=message)
        if not ok:
            failures.append(info)

    for idx, task in enumerate(picked, 1):
        target = worker_targets[idx - 1]
        _spawn_target(target)
        task_id = _ascii_protocol_text(str(task.get("id") or ""), fallback=f"TASK-{idx}", max_len=48)
        task_title = _ascii_protocol_text(str(task.get("title") or ""), fallback=f"Goal item {idx}", max_len=80)
        files_raw = task.get("files") or []
        files_safe = [
            _ascii_protocol_text(str(path), fallback="path", max_len=80)
            for path in files_raw
        ]
        files = ", ".join(files_safe) if files_safe else "-"
        msg = (
            f"Task assigned by {lead_token}. "
            f"task_id={task_id} title={task_title} files={files}. "
            "Open plans/tasks.json for full details. "
            "Claim lock before editing and report completion back to lead."
        )
        _send_brief(target, msg)

    if args.with_review:
        review_token = f"{base}:review"
        _spawn_target(review_token)
        _send_brief(
            review_token,
            (
                f"You are review for {lead_token}. "
                "Review worker outputs for correctness, architecture fit, and regression risk."
            ),
        )

    if args.with_verify:
        verify_token = f"{base}:verify"
        _spawn_target(verify_token)
        _send_brief(
            verify_token,
            (
                f"You are verify for {lead_token}. "
                "Run or request targeted verification and summarize pass/fail evidence."
            ),
        )

    print(f"Lead: {lead_token}")
    print(f"Assigned tasks: {len(picked)} / ready {len(ready)}")
    for idx, task in enumerate(picked, 1):
        print(f"- {worker_targets[idx - 1]} <= {task.get('id')} {task.get('title')}")
    if args.with_review:
        print(f"- spawned quality role: {base}:review")
    if args.with_verify:
        print(f"- spawned quality role: {base}:verify")

    if failures:
        print("Auto orchestration finished with failures:", file=sys.stderr)
        for item in failures:
            print(f"- {item}", file=sys.stderr)
        return 2
    return 0


def _cmd_lead(root: Path, args: argparse.Namespace) -> int:
    auto_args = argparse.Namespace(
        provider=(args.provider or "codex"),
        lead_instance=(args.lead_instance or "lead"),
        max_workers=int(args.max_workers),
        goal=(args.goal or "").strip(),
        with_review=not bool(args.fast),
        with_verify=not bool(args.fast),
        deliver=not bool(args.no_deliver),
        no_worktree=bool(args.no_worktree),
        branch_prefix=(args.branch_prefix or "agent"),
        dir=(args.dir or ""),
        existing=bool(args.existing),
        auto_ignore=bool(args.auto_ignore),
        setup=bool(args.setup),
        run_tests=bool(args.run_tests),
        test_cmd=(args.test_cmd or ""),
        direction=(args.direction or "right"),
        percent=int(args.percent),
        resume=bool(args.resume),
        auto=bool(args.auto),
    )
    return _cmd_auto(root, auto_args)


def _cmd_plan(root: Path, args: argparse.Namespace) -> int:
    feature = args.feature.strip()
    if not feature:
        print("Feature name required.", file=sys.stderr)
        return 2

    date = time.strftime("%Y-%m-%d")
    slug = _sanitize_slug(feature)
    plans_dir = root / "docs" / "plans"
    plans_dir.mkdir(parents=True, exist_ok=True)
    path = plans_dir / f"{date}-{slug}.md"
    if path.exists() and not args.force:
        print(f"Plan already exists: {path}", file=sys.stderr)
        print("Use --force to overwrite.", file=sys.stderr)
        return 2

    goal = args.goal.strip() if args.goal else "TBD"
    arch = args.arch.strip() if args.arch else "TBD"
    tech = args.tech.strip() if args.tech else "TBD"

    content = (
        f"# {feature} Implementation Plan\n\n"
        "> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.\n\n"
        f"**Goal:** {goal}\n\n"
        f"**Architecture:** {arch}\n\n"
        f"**Tech Stack:** {tech}\n\n"
        "---\n\n"
        "### Task 1: \n\n"
        "**Files:**\n"
        "- Create: \n"
        "- Modify: \n"
        "- Test: \n\n"
        "**Step 1: Write the failing test**\n\n"
        "```python\n"
        "def test_example():\n"
        "    assert True\n"
        "```\n\n"
        "**Step 2: Run test to verify it fails**\n\n"
        "Run: `pytest path/to/test.py::test_example -v`\n"
        "Expected: FAIL\n\n"
        "**Step 3: Write minimal implementation**\n\n"
        "**Step 4: Run test to verify it passes**\n\n"
        "**Step 5: Commit**\n"
    )
    path.write_text(content, encoding="utf-8")
    print(f"Plan created: {path}")
    return 0


def _cmd_dispatch(root: Path, _args: argparse.Namespace) -> int:
    data = load_tasks(root)
    tasks = data["tasks"]

    done_ids = {str(t.get("id") or "") for t in tasks if str(t.get("status") or "") in ("done", "cancelled")}
    open_tasks = [t for t in tasks if str(t.get("status") or "") not in ("done", "cancelled")]

    ready: List[dict] = []
    blocked: List[dict] = []
    for task in open_tasks:
        deps = task.get("deps") or []
        if all(dep in done_ids for dep in deps):
            ready.append(task)
        else:
            blocked.append(task)

    groups: List[List[dict]] = []
    group_files: List[set] = []
    for task in ready:
        files = set(task.get("files") or [])
        placed = False
        for idx, gfiles in enumerate(group_files):
            if not (files & gfiles):
                groups[idx].append(task)
                gfiles.update(files)
                placed = True
                break
        if not placed:
            groups.append([task])
            group_files.append(set(files))

    print("Dispatch Groups (parallel-ready):")
    if not groups:
        print("None")
    for i, group in enumerate(groups, 1):
        print(f"Group {i}:")
        for task in group:
            files = ", ".join(task.get("files") or []) or "-"
            owner = task.get("owner") or "-"
            print(f"- {task.get('id')} | {task.get('title')} | owner={owner} | files={files}")

    if blocked:
        print("Blocked (deps not satisfied):")
        for task in blocked:
            deps = ", ".join(task.get("deps") or []) or "-"
            print(f"- {task.get('id')} | {task.get('title')} | deps={deps}")

    rec = _recommend_team(tasks)
    print(f"Suggested team size: {rec['recommended']}")
    return 0


def main(argv: List[str]) -> int:
    parser = argparse.ArgumentParser(prog=TEAM_PROG, description="Team collaboration utilities")
    sub = parser.add_subparsers(dest="command", help="Commands")

    sub.add_parser("init", help="Initialize team workspace under plans/")

    task_parser = sub.add_parser("task", help="Task operations")
    task_sub = task_parser.add_subparsers(dest="task_cmd", help="Task commands")

    add_parser = task_sub.add_parser("add", help="Add a task")
    add_parser.add_argument("title", help="Short task title")
    add_parser.add_argument("--desc", default="", help="Longer description")
    add_parser.add_argument("--files", default="", help="Comma-separated file list")
    add_parser.add_argument("--deps", default="", help="Comma-separated task ids")
    add_parser.add_argument("--risk", default="low", choices=("low", "medium", "high"), help="Risk level")
    add_parser.add_argument("--owner", default="", help="Owner name")
    add_parser.add_argument("--status", default="open", choices=TASK_STATUSES, help="Initial status")

    list_parser = task_sub.add_parser("list", help="List tasks")
    list_parser.add_argument("--status", default="", help="Filter by status")
    list_parser.add_argument("--owner", default="", help="Filter by owner")
    list_parser.add_argument("--sort", default="id", choices=("id", "status", "owner"), help="Sort order")

    show_parser = task_sub.add_parser("show", help="Show task detail")
    show_parser.add_argument("task_id")

    claim_parser = task_sub.add_parser("claim", help="Claim a task")
    claim_parser.add_argument("task_id")
    claim_parser.add_argument("--owner", default="", help="Owner name")
    claim_parser.add_argument("--force", action="store_true", help="Claim even if conflicts exist")

    set_parser = task_sub.add_parser("set", help="Update task status or owner")
    set_parser.add_argument("task_id")
    set_parser.add_argument("--status", default="", help="New status")
    set_parser.add_argument("--owner", default=None, help="New owner")

    msg_parser = sub.add_parser("msg", help="Messaging")
    msg_sub = msg_parser.add_subparsers(dest="msg_cmd", help="Message commands")

    broadcast_parser = msg_sub.add_parser("broadcast", help="Send broadcast")
    broadcast_parser.add_argument("message")
    broadcast_parser.add_argument("--from", dest="sender", default="", help="Sender name")

    dm_parser = msg_sub.add_parser("dm", help="Send private message")
    dm_parser.add_argument("to", help="Recipient name")
    dm_parser.add_argument("message")
    dm_parser.add_argument("--from", dest="sender", default="", help="Sender name")
    dm_parser.add_argument("--deliver", dest="deliver", action="store_true", help="Also deliver to running provider:instance via ask")
    dm_parser.add_argument("--no-deliver", dest="deliver", action="store_false", help="Write only to plans/dm log")
    dm_parser.add_argument("--ack", dest="ack", action="store_true", help="Emit transport ACK back to sender after successful live delivery")
    dm_parser.add_argument("--no-ack", dest="ack", action="store_false", help="Disable transport ACK emission")
    dm_parser.set_defaults(deliver=True)
    dm_parser.set_defaults(ack=True)

    lock_parser = sub.add_parser("lock", help="Lock a file to prevent conflicts")
    lock_parser.add_argument("path")
    lock_parser.add_argument("--owner", default="", help="Owner name")
    lock_parser.add_argument("--task", dest="task_id", default="", help="Related task id")
    lock_parser.add_argument("--force", action="store_true", help="Override existing lock")

    unlock_parser = sub.add_parser("unlock", help="Unlock a file")
    unlock_parser.add_argument("path")
    unlock_parser.add_argument("--owner", default="", help="Owner name")
    unlock_parser.add_argument("--force", action="store_true", help="Unlock without ownership")

    sub.add_parser("locks", help="List locks")
    sub.add_parser("recommend", help="Recommend team size and roles")
    worktree_parser = sub.add_parser("worktree", help="Create a git worktree (Superpowers style)")
    worktree_parser.add_argument("branch", help="Branch name for new worktree")
    worktree_parser.add_argument("--dir", default="", help="Worktree root directory")
    worktree_parser.add_argument("--existing", action="store_true", help="Use existing branch instead of creating")
    worktree_parser.add_argument("--auto-ignore", action="store_true", help="Add worktree dir to .gitignore if missing")
    worktree_parser.add_argument("--setup", action="store_true", help="Run basic dependency setup")
    worktree_parser.add_argument("--run-tests", action="store_true", help="Run default test command after setup")
    worktree_parser.add_argument("--test-cmd", default="", help="Explicit test command to run")

    spawn_parser = sub.add_parser("spawn", help="Spawn a teammate instance in a new pane")
    spawn_parser.add_argument("target", nargs="?", default="codex", help="Provider token (e.g. codex:review)")
    spawn_parser.add_argument("--instance", default="", help="Override instance name (e.g. review)")
    spawn_parser.add_argument("--no-worktree", action="store_true", help="Spawn in current repo instead of a new worktree")
    spawn_parser.add_argument("--branch", default="", help="Worktree branch name (default: agent/<provider>-<instance>)")
    spawn_parser.add_argument("--dir", default="", help="Worktree root directory")
    spawn_parser.add_argument("--existing", action="store_true", help="Use existing branch instead of creating")
    spawn_parser.add_argument("--auto-ignore", action="store_true", help="Add worktree dir to .gitignore if missing")
    spawn_parser.add_argument("--setup", action="store_true", help="Run basic dependency setup")
    spawn_parser.add_argument("--run-tests", action="store_true", help="Run default test command after setup")
    spawn_parser.add_argument("--test-cmd", default="", help="Explicit test command to run")
    spawn_parser.add_argument("--direction", default="right", choices=("right", "bottom"), help="Pane split direction")
    spawn_parser.add_argument("--percent", default=50, type=int, help="Split percent for new pane")
    spawn_parser.add_argument("--resume", action="store_true", help=f"Resume context for spawned {CLI_CMD}")
    spawn_parser.add_argument("--auto", action="store_true", help=f"Full auto permission mode for spawned {CLI_CMD}")
    spawn_parser.add_argument("--current-lead", dest="current_lead", action="store_true", help="Also start <provider>:lead in current pane")
    spawn_parser.add_argument("--no-current-lead", dest="current_lead", action="store_false", help="Do not start <provider>:lead in current pane")
    spawn_parser.set_defaults(current_lead=False)

    auto_parser = sub.add_parser("auto", help="Lead auto-orchestration: spawn teammates and assign ready tasks")
    auto_parser.add_argument("--provider", default="codex", help="Provider token for team (e.g. codex or codex:lead)")
    auto_parser.add_argument("--lead-instance", default="lead", help="Lead instance name")
    auto_parser.add_argument("--max-workers", default=3, type=int, help="Maximum worker teammates to spawn")
    auto_parser.add_argument("--goal", default="", help="High-level goal; if no ready tasks, auto-generate tasks from this goal")
    auto_parser.add_argument("--with-review", dest="with_review", action="store_true", help="Spawn review teammate")
    auto_parser.add_argument("--no-review", dest="with_review", action="store_false", help="Skip review teammate")
    auto_parser.add_argument("--with-verify", dest="with_verify", action="store_true", help="Spawn verify teammate")
    auto_parser.add_argument("--no-verify", dest="with_verify", action="store_false", help="Skip verify teammate")
    auto_parser.set_defaults(with_review=True, with_verify=True)
    auto_parser.add_argument("--deliver", dest="deliver", action="store_true", help="Deliver assignment messages via team DM")
    auto_parser.add_argument("--no-deliver", dest="deliver", action="store_false", help="Do not deliver assignment messages")
    auto_parser.set_defaults(deliver=True)
    auto_parser.add_argument("--no-worktree", action="store_true", help="Spawn in current repo instead of new worktrees")
    auto_parser.add_argument("--branch-prefix", default="agent", help="Worktree branch prefix")
    auto_parser.add_argument("--dir", default="", help="Worktree root directory")
    auto_parser.add_argument("--existing", action="store_true", help="Use existing branch instead of creating")
    auto_parser.add_argument("--auto-ignore", action="store_true", help="Add worktree dir to .gitignore if missing")
    auto_parser.add_argument("--setup", action="store_true", help="Run basic dependency setup in each worktree")
    auto_parser.add_argument("--run-tests", action="store_true", help="Run default test command after setup")
    auto_parser.add_argument("--test-cmd", default="", help="Explicit test command to run")
    auto_parser.add_argument("--direction", default="right", choices=("right", "bottom"), help="Pane split direction")
    auto_parser.add_argument("--percent", default=50, type=int, help="Split percent for each spawned pane")
    auto_parser.add_argument("--resume", action="store_true", help="Resume context for spawned teammates")
    auto_parser.add_argument("--auto", action="store_true", help="Full auto permission mode for spawned teammates")

    lead_parser = sub.add_parser("lead", help="Lead-mode orchestration from a single user goal")
    lead_parser.add_argument("goal", help="Goal text from user")
    lead_parser.add_argument("--provider", default="codex", help="Provider token (default: codex)")
    lead_parser.add_argument("--lead-instance", default="lead", help="Lead instance name")
    lead_parser.add_argument("--max-workers", default=3, type=int, help="Maximum workers")
    lead_parser.add_argument("--fast", action="store_true", help="Skip review/verify teammates for speed")
    lead_parser.add_argument("--no-deliver", action="store_true", help="Do not deliver assignment DMs")
    lead_parser.add_argument("--no-worktree", action="store_true", help="Spawn in current repo instead of new worktrees")
    lead_parser.add_argument("--branch-prefix", default="agent", help="Worktree branch prefix")
    lead_parser.add_argument("--dir", default="", help="Worktree root directory")
    lead_parser.add_argument("--existing", action="store_true", help="Use existing branch instead of creating")
    lead_parser.add_argument("--auto-ignore", action="store_true", help="Add worktree dir to .gitignore if missing")
    lead_parser.add_argument("--setup", action="store_true", help="Run basic dependency setup in each worktree")
    lead_parser.add_argument("--run-tests", action="store_true", help="Run default test command after setup")
    lead_parser.add_argument("--test-cmd", default="", help="Explicit test command to run")
    lead_parser.add_argument("--direction", default="right", choices=("right", "bottom"), help="Pane split direction")
    lead_parser.add_argument("--percent", default=50, type=int, help="Split percent for each spawned pane")
    lead_parser.add_argument("--resume", action="store_true", help="Resume context for spawned teammates")
    lead_parser.add_argument("--auto", action="store_true", help="Full auto permission mode for spawned teammates")

    plan_parser = sub.add_parser("plan", help="Create a plan doc (Superpowers writing-plans)")
    plan_parser.add_argument("feature", help="Feature name")
    plan_parser.add_argument("--goal", default="", help="Goal summary")
    plan_parser.add_argument("--arch", default="", help="Architecture summary")
    plan_parser.add_argument("--tech", default="", help="Tech stack summary")
    plan_parser.add_argument("--force", action="store_true", help="Overwrite existing plan")

    sub.add_parser("dispatch", help="Suggest parallel task groups")

    args = parser.parse_args(argv)
    root = get_repo_root()

    git_required_commands = {"init", "worktree", "spawn", "auto", "lead"}
    if args.command in git_required_commands:
        ok, created_git, git_msg = _ensure_git_repo(root)
        if not ok:
            print(git_msg, file=sys.stderr)
            return 2
        if created_git:
            print(f"Initialized git repository: {root}")

    if args.command == "init":
        return _cmd_init(root)

    if args.command == "task":
        if args.task_cmd == "add":
            return _cmd_task_add(root, args)
        if args.task_cmd == "list":
            return _cmd_task_list(root, args)
        if args.task_cmd == "show":
            return _cmd_task_show(root, args)
        if args.task_cmd == "claim":
            return _cmd_task_claim(root, args)
        if args.task_cmd == "set":
            return _cmd_task_set(root, args)
        task_parser.print_help()
        return 1

    if args.command == "msg":
        if args.msg_cmd == "broadcast":
            return _cmd_msg_broadcast(root, args)
        if args.msg_cmd == "dm":
            return _cmd_msg_dm(root, args)
        msg_parser.print_help()
        return 1

    if args.command == "lock":
        return _cmd_lock(root, args)

    if args.command == "unlock":
        return _cmd_unlock(root, args)

    if args.command == "locks":
        return _cmd_locks(root, args)

    if args.command == "recommend":
        return _cmd_recommend(root, args)

    if args.command == "worktree":
        return _cmd_worktree(root, args)

    if args.command == "spawn":
        return _cmd_spawn(root, args)

    if args.command == "auto":
        return _cmd_auto(root, args)

    if args.command == "lead":
        return _cmd_lead(root, args)

    if args.command == "plan":
        return _cmd_plan(root, args)

    if args.command == "dispatch":
        return _cmd_dispatch(root, args)

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
