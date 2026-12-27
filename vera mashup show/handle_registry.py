from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

REGISTRY_PATH = Path(__file__).resolve().parent / "top_handles.json"
PLATFORM_ALIASES = {
    "twitter": "x",
    "facebook": "facebook_reels",
    "fb": "facebook_reels",
    "reels": "facebook_reels",
}


@lru_cache(maxsize=1)
def load_registry() -> dict:
    with REGISTRY_PATH.open("r", encoding="utf-8") as registry_file:
        return json.load(registry_file)


def normalize_platform(platform: str | None) -> str | None:
    if not platform:
        return None
    normalized = platform.strip().lower()
    return PLATFORM_ALIASES.get(normalized, normalized)


def get_handles(
    platform: str | None = None,
    query: str | None = None,
    limit: int = 100,
) -> list[dict]:
    registry = load_registry()
    normalized_platform = normalize_platform(platform)
    normalized_query = query.strip().lower() if query else None
    safe_limit = max(0, min(limit, 100))

    entries = registry["handles"]
    if normalized_platform:
        entries = [entry for entry in entries if entry["platform"] == normalized_platform]
    if normalized_query:
        entries = [
            entry
            for entry in entries
            if normalized_query in entry["handle"].lower()
            or normalized_query in entry["name"].lower()
        ]
    return entries[:safe_limit]


def get_registry_metadata() -> dict:
    registry = load_registry()
    return {
        "selection": registry["selection"],
        "retrieved_at": registry["retrieved_at"],
        "sources": registry["sources"],
    }
