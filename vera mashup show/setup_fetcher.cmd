@echo off
cd /d "C:\vera mashup show"

> auto_license_fetcher.py (
  echo import json
  echo import os
  echo from datetime import datetime, timezone
  echo from pathlib import Path
  echo import requests
  echo.
  echo BASE_DIR = Path^(__file__^).resolve^(^).parent
  echo API_KEY = os.getenv^("GIPHY_API_KEY", ""^).strip^(^)
  echo MANIFEST_PATH = BASE_DIR / "licensed_assets_manifest.json"
  echo MONTHLY_CAP_MB = 9.5 * 1024
  echo.
  echo def load_manifest^(^):
  echo     if MANIFEST_PATH.exists^(^):
  echo         return json.loads^(MANIFEST_PATH.read_text^(encoding="utf-8"^)^)
  echo     return {"total_mb": 0.0, "assets": []}
  echo.
  echo def fetch_giphy^(query: str, limit: int = 2, rating: str = "pg"^):
  echo     if not API_KEY:
  echo         raise RuntimeError^("GIPHY_API_KEY is not configured"^)
  echo     resp = requests.get^("https://api.giphy.com/v1/gifs/search", params={"api_key": API_KEY, "q": query, "limit": limit, "rating": rating, "lang": "en"}, timeout=15^)
  echo     resp.raise_for_status^(^)
  echo     data = resp.json^(^)
  echo     manifest = load_manifest^(^)
  echo     logged = []
  echo     for item in data.get^("data", []^):
  echo         images = item.get^("images", {}^)
  echo         mp4_info = images.get^("original_mp4"^) or images.get^("original"^) or {}
  echo         mp4_url = mp4_info.get^("mp4"^) or mp4_info.get^("url"^)
  echo         if not mp4_url:
  echo             continue
  echo         raw_size = mp4_info.get^("mp4_size"^) or mp4_info.get^("size"^) or 0
  echo         est_mb = round^(int^(raw_size^) / ^(1024 * 1024^), 2^)
  echo         if manifest["total_mb"] + est_mb ^> MONTHLY_CAP_MB:
  echo             break
  echo         record = {"id": f"giphy_{item['id']}", "source": "GIPHY", "title": item.get^("title", ""^), "creator": item.get^("username"^) or "GIPHY", "source_url": item.get^("url"^), "download_url": mp4_url, "rating": item.get^("rating", rating^), "est_mb": est_mb, "query": query, "status": "needs_license_check", "reuse_allowed": False, "reuse_reason": "manual_license_review_required", "fetched_at": datetime.now^(timezone.utc^).isoformat^(^)}
  echo         manifest["assets"].append^(record^)
  echo         manifest["total_mb"] = round^(manifest["total_mb"] + est_mb, 2^)
  echo         logged.append^(record^)
  echo     MANIFEST_PATH.write_text^(json.dumps^(manifest, indent=2^), encoding="utf-8"^)
  echo     return logged
  echo.
  echo def get_reusable_assets^(^) -^> list[dict]:
  echo     manifest = load_manifest^(^)
  echo     return [asset for asset in manifest.get^("assets", []^) if asset.get^("status"^) == "approved" and asset.get^("reuse_allowed"^) is True]
  echo.
  echo if __name__ == "__main__":
  echo     topic = input^("Search GIPHY keyword ^(default: funny cartoon dance^): "^).strip^(^) or "funny cartoon dance"
  echo     results = fetch_giphy^(topic, limit=2^)
  echo     print^(f"Logged {len(results)} GIPHY clips for '{topic}'."^)
)

> fetch_giphy.bat (
  echo @echo off
  echo cd /d "C:\vera mashup show"
  echo python auto_license_fetcher.py
  echo pause
)

python auto_license_fetcher.py
pause