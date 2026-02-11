from __future__ import annotations

import re
from typing import Iterable

DEFAULT_INSTANCE = "lead"

ALLOWED_PROVIDERS = {"codex", "gemini", "opencode", "claude", "droid"}

_INSTANCE_RE = re.compile(r"[^a-zA-Z0-9_-]+")
_SESSION_FILENAMES = {
    "codex": ".codex-session",
    "gemini": ".gemini-session",
    "opencode": ".opencode-session",
    "claude": ".claude-session",
    "droid": ".droid-session",
}


def normalize_instance(value: str | None, *, default: str = DEFAULT_INSTANCE) -> str:
    raw = (value or "").strip().lower()
    if not raw:
        return default
    slug = _INSTANCE_RE.sub("-", raw).strip("-")
    return slug or default


def parse_provider_token(
    token: str | None,
    *,
    allow_unknown: bool = False,
    default_instance: str = DEFAULT_INSTANCE,
) -> tuple[str, str]:
    raw = (token or "").strip().lower()
    if not raw:
        return "", ""
    provider = raw
    instance = ""
    if ":" in raw:
        provider, instance = raw.split(":", 1)
    provider = provider.strip()
    instance = normalize_instance(instance, default=default_instance)
    if not provider:
        return "", ""
    if not allow_unknown and provider not in ALLOWED_PROVIDERS:
        return "", ""
    return provider, instance


def format_provider_key(
    provider: str | None,
    instance: str | None,
    *,
    default_instance: str = DEFAULT_INSTANCE,
) -> str:
    prov = (provider or "").strip().lower()
    inst = normalize_instance(instance, default=default_instance)
    if not prov:
        return ""
    return f"{prov}:{inst}"


def provider_key_candidates(
    provider_token: str | None,
    *,
    allow_unknown: bool = True,
    default_instance: str = DEFAULT_INSTANCE,
) -> list[str]:
    prov, inst = parse_provider_token(provider_token, allow_unknown=allow_unknown, default_instance=default_instance)
    if not prov:
        return []
    key = format_provider_key(prov, inst, default_instance=default_instance)
    candidates = [key]
    # Back-compat: allow base provider key without instance.
    if inst == default_instance:
        candidates.append(prov)
    return candidates


def normalize_provider_list(
    tokens: Iterable[str],
    *,
    allow_unknown: bool = False,
    default_instance: str = DEFAULT_INSTANCE,
) -> tuple[list[str], dict[str, str]]:
    providers: list[str] = []
    instances: dict[str, str] = {}
    seen: set[str] = set()
    for token in tokens:
        prov, inst = parse_provider_token(token, allow_unknown=allow_unknown, default_instance=default_instance)
        if not prov:
            continue
        if prov in instances and instances[prov] != inst:
            raise ValueError(f"multiple instances for provider {prov}: {instances[prov]} vs {inst}")
        instances[prov] = inst
        if prov in seen:
            continue
        seen.add(prov)
        providers.append(prov)
    return providers, instances


def session_filename(
    provider: str | None,
    instance: str | None = None,
    *,
    default_instance: str = DEFAULT_INSTANCE,
) -> str:
    base = _SESSION_FILENAMES.get((provider or "").strip().lower() or "")
    if not base:
        return ""
    inst = normalize_instance(instance, default=default_instance)
    if inst == default_instance:
        return base
    return f"{base}.{inst}"


def session_filename_for_token(
    provider_token: str | None,
    *,
    default_instance: str = DEFAULT_INSTANCE,
) -> str:
    base, inst = parse_provider_token(provider_token, allow_unknown=True, default_instance=default_instance)
    return session_filename(base, inst, default_instance=default_instance)
