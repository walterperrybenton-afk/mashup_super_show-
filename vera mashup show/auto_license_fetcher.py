import json
import os
from datetime import datetime, timezone
from pathlib import Path
import requests

from secret_lockbox import get_secret

BASE_DIR = Path(__file__).resolve().parent
API_KEY = os.getenv("GIPHY_API_KEY", "").strip()
MANIFEST_PATH = BASE_DIR / "licensed_assets_manifest.json"
SOFT_CAP_MB = 9.5 * 1024
HARD_CAP_MB = 9.8 * 1024

def load_manifest():
    if MANIFEST_PATH.exists():
        return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    return {"total_mb": 0.0, "assets": []}

def fetch_giphy(query: str, limit: int = 2, rating: str = "pg"):
    api_key = API_KEY or get_secret("GIPHY_API_KEY")
    if not api_key:
        raise RuntimeError("GIPHY_API_KEY is not configured")

    resp = requests.get("https://api.giphy.com/v1/gifs/search", params={"api_key": api_key, "q": query, "limit": limit, "rating": rating, "lang": "en"}, timeout=15)
    resp.raise_for_status()
    data = resp.json()
    manifest = load_manifest()
    logged = []
    for item in data.get("data", []):
        images = item.get("images", {})
        mp4_info = images.get("original_mp4") or images.get("original") or {}
        mp4_url = mp4_info.get("mp4") or mp4_info.get("url")
        if not mp4_url:
            continue
        raw_size = mp4_info.get("mp4_size") or mp4_info.get("size") or 0
        est_mb = round(int(raw_size) / (1024 * 1024), 2)
        if manifest["total_mb"] + est_mb > HARD_CAP_MB:
            break
        record = {
            "id": f"giphy_{item['id']}",
            "source": "GIPHY",
            "title": item.get("title", ""),
            "creator": item.get("username") or "GIPHY",
            "source_url": item.get("url"),
            "download_url": mp4_url,
            "rating": item.get("rating", rating),
            "est_mb": est_mb,
            "query": query,
            "status": "needs_license_check",
            "reuse_allowed": False,
            "reuse_reason": "manual_license_review_required",
            "fetched_at": datetime.now(timezone.utc).isoformat(),
        }
        manifest["assets"].append(record)
        manifest["total_mb"] = round(manifest["total_mb"] + est_mb, 2)
        logged.append(record)
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return logged


def get_reusable_assets() -> list[dict]:
    manifest = load_manifest()
    return [
        asset
        for asset in manifest.get("assets", [])
        if asset.get("status") == "approved"
        and asset.get("reuse_allowed") is True
    ]


def get_data_budget() -> dict:
    manifest = load_manifest()
    used_mb = float(manifest.get("total_mb", 0))
    return {
        "used_mb": used_mb,
        "soft_cap_mb": SOFT_CAP_MB,
        "hard_cap_mb": HARD_CAP_MB,
        "remaining_hard_mb": max(0.0, HARD_CAP_MB - used_mb),
        "over_soft_cap": used_mb > SOFT_CAP_MB,
        "over_hard_cap": used_mb > HARD_CAP_MB,
    }

if __name__ == "__main__":
    topic = input("Search GIPHY keyword ^(default: funny cartoon dance^): ").strip() or "funny cartoon dance"
    results = fetch_giphy(topic, limit=2)
    print(f"Logged {len(results)} GIPHY clips for '{topic}'.")
