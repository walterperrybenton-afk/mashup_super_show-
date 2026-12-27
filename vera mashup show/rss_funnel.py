import os
import re
import sqlite3
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
import requests

from secret_lockbox import get_secret

BASE_DIR = Path(__file__).resolve().parent
CHANNELS_FILE = BASE_DIR / "channels.txt"
DB_PATH = Path(os.getenv("RAILWAY_VOLUME_MOUNT_PATH") or BASE_DIR) / "youtube_funnel.sqlite3"
API_KEY = os.getenv("YOUTUBE_API_KEY", "").strip()

NS = {"atom": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}


def _ensure_column(conn: sqlite3.Connection, table: str, column: str, definition: str) -> None:
    columns = {row[1] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in columns:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def init_db(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS candidates (
            video_id TEXT PRIMARY KEY,
            channel_id TEXT,
            title TEXT,
            view_count INTEGER DEFAULT 0,
            verified INTEGER DEFAULT 0,
            license TEXT NOT NULL DEFAULT '',
            embeddable INTEGER NOT NULL DEFAULT 0,
            reuse_allowed INTEGER NOT NULL DEFAULT 0,
            reuse_checked_at TEXT,
            reuse_reason TEXT NOT NULL DEFAULT '',
            source_url TEXT NOT NULL DEFAULT '',
            attribution TEXT NOT NULL DEFAULT '',
            updated_at TEXT
        )
        """
    )
    _ensure_column(conn, "candidates", "license", "TEXT NOT NULL DEFAULT ''")
    _ensure_column(conn, "candidates", "embeddable", "INTEGER NOT NULL DEFAULT 0")
    _ensure_column(conn, "candidates", "reuse_allowed", "INTEGER NOT NULL DEFAULT 0")
    _ensure_column(conn, "candidates", "reuse_checked_at", "TEXT")
    _ensure_column(conn, "candidates", "reuse_reason", "TEXT NOT NULL DEFAULT ''")
    _ensure_column(conn, "candidates", "source_url", "TEXT NOT NULL DEFAULT ''")
    _ensure_column(conn, "candidates", "attribution", "TEXT NOT NULL DEFAULT ''")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS quota_log (
            day_utc TEXT PRIMARY KEY,
            batch_calls INTEGER NOT NULL DEFAULT 0,
            search_calls INTEGER NOT NULL DEFAULT 0,
            units_spent INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    conn.commit()


def fetch_rss_ids(max_per_channel: int = 15) -> list[tuple[str, str, str]]:
    # YOUTUBE_CHANNEL_IDS (comma or space separated) overrides channels.txt.
    channels = re.split(r"[,\s]+", os.getenv("YOUTUBE_CHANNEL_IDS", "").strip())
    if channels == [""]:
        if not CHANNELS_FILE.exists():
            return []
        channels = CHANNELS_FILE.read_text(encoding="utf-8").splitlines()
    rows = []
    for raw in channels:
        cid = raw.strip()
        if not cid or cid.startswith("#"):
            continue
        url = f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}"
        resp = requests.get(url, timeout=15)
        resp.raise_for_status()
        root = ET.fromstring(resp.text)
        for entry in root.findall("atom:entry", NS)[:max_per_channel]:
            vid_el = entry.find("yt:videoId", NS)
            title_el = entry.find("atom:title", NS)
            if vid_el is not None and vid_el.text:
                rows.append((vid_el.text.strip(), cid, (title_el.text or "").strip()))
    return rows


def _is_reusable(status: dict) -> bool:
    return (
        status.get("license") == "creativeCommon"
        and status.get("privacyStatus") == "public"
        and bool(status.get("embeddable"))
    )


def failing_videos(video_ids: list[str]) -> list[str]:
    """Ask YouTube again and return the videos that may no longer be reused."""
    api_key = API_KEY or get_secret("YOUTUBE_API_KEY")
    if not api_key:
        raise RuntimeError("YOUTUBE_API_KEY is missing")
    passing = set()
    for i in range(0, len(video_ids), 50):
        resp = requests.get(
            "https://www.googleapis.com/youtube/v3/videos",
            params={"key": api_key, "part": "status", "id": ",".join(video_ids[i : i + 50])},
            timeout=15,
        )
        resp.raise_for_status()
        passing.update(
            it["id"] for it in resp.json().get("items", []) if _is_reusable(it.get("status", {}))
        )
    return [vid for vid in video_ids if vid not in passing]


def seed_and_verify(keywords: list[str] | None = None, limit: int = 100) -> list[dict]:
    keywords = [k.lower() for k in (keywords or [])]
    conn = sqlite3.connect(DB_PATH)
    init_db(conn)
    now = datetime.now(timezone.utc).isoformat()
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    for vid, cid, title in fetch_rss_ids():
        conn.execute(
            """
            INSERT INTO candidates (video_id, channel_id, title, view_count, verified, updated_at)
            VALUES (?, ?, ?, 0, 0, ?)
            ON CONFLICT(video_id) DO NOTHING
            """,
            (vid, cid, title, now),
        )
    conn.commit()

    needs_reuse_check = [
        r[0]
        for r in conn.execute(
            "SELECT video_id FROM candidates WHERE verified = 0 OR reuse_checked_at IS NULL"
        ).fetchall()
    ]

    api_key = API_KEY or get_secret("YOUTUBE_API_KEY")
    if api_key and needs_reuse_check:
        for i in range(0, len(needs_reuse_check), 50):
            chunk = needs_reuse_check[i : i + 50]
            resp = requests.get(
                "https://www.googleapis.com/youtube/v3/videos",
                params={
                    "key": api_key,
                    "part": "snippet,statistics,status",
                    "id": ",".join(chunk),
                },
                timeout=15,
            )
            resp.raise_for_status()
            items_by_id = {it["id"]: it for it in resp.json().get("items", [])}
            for vid in chunk:
                it = items_by_id.get(vid)
                if not it:
                    conn.execute(
                        """
                        UPDATE candidates
                        SET verified = 1,
                            reuse_allowed = 0,
                            reuse_checked_at = ?,
                            reuse_reason = 'video unavailable',
                            updated_at = ?
                        WHERE video_id = ?
                        """,
                        (now, now, vid),
                    )
                    continue

                snippet = it.get("snippet", {})
                status = it.get("status", {})
                views = int(it.get("statistics", {}).get("viewCount", 0) or 0)
                title = snippet.get("title", "")
                channel_title = snippet.get("channelTitle", "")
                license_name = status.get("license", "")
                embeddable = bool(status.get("embeddable", False))
                reuse_allowed = _is_reusable(status)
                reuse_reason = (
                    "creative_common_public_embeddable"
                    if reuse_allowed
                    else "requires creativeCommon license, public privacy, and embeddable status"
                )
                attribution = (
                    f"{channel_title} - {title}" if channel_title and title else title
                )
                conn.execute(
                    """
                    UPDATE candidates
                    SET title = COALESCE(NULLIF(?, ''), title),
                        view_count = ?,
                        verified = 1,
                        license = ?,
                        embeddable = ?,
                        reuse_allowed = ?,
                        reuse_checked_at = ?,
                        reuse_reason = ?,
                        source_url = ?,
                        attribution = ?,
                        updated_at = ?
                    WHERE video_id = ?
                    """,
                    (
                        title,
                        views,
                        license_name,
                        int(embeddable),
                        int(reuse_allowed),
                        now,
                        reuse_reason,
                        f"https://www.youtube.com/watch?v={vid}",
                        attribution,
                        now,
                        vid,
                    ),
                )
            conn.execute(
                """
                INSERT INTO quota_log (day_utc, batch_calls, search_calls, units_spent)
                VALUES (?, 1, 0, 1)
                ON CONFLICT(day_utc) DO UPDATE SET
                    batch_calls = batch_calls + 1,
                    units_spent = units_spent + 1
                """,
                (day,),
            )
        conn.commit()

    rows = conn.execute(
        """
        SELECT video_id, channel_id, title, view_count, verified, license,
               embeddable, reuse_allowed, reuse_reason, source_url, attribution
        FROM candidates
        WHERE reuse_allowed = 1
        """
    ).fetchall()
    conn.close()

    ranked = []
    for (
        vid,
        cid,
        title,
        views,
        verified,
        license_name,
        embeddable,
        reuse_allowed,
        reuse_reason,
        source_url,
        attribution,
    ) in rows:
        hits = sum(1 for kw in keywords if kw in (title or "").lower())
        score = hits * 1_000_000 + (views or 0)
        ranked.append(
            {
                "video_id": vid,
                "channel_id": cid,
                "title": title,
                "views": views or 0,
                "verified": bool(verified),
                "license": license_name,
                "embeddable": bool(embeddable),
                "reuse_allowed": bool(reuse_allowed),
                "reuse_reason": reuse_reason,
                "source_url": source_url,
                "attribution": attribution,
                "score": score,
            }
        )
    ranked.sort(key=lambda r: r["score"], reverse=True)
    return ranked[:limit]


def get_reusable_candidates(limit: int = 100) -> list[dict]:
    conn = sqlite3.connect(DB_PATH)
    init_db(conn)
    rows = conn.execute(
        """
        SELECT video_id, channel_id, title, view_count, verified, license,
               embeddable, reuse_allowed, reuse_reason, source_url, attribution
        FROM candidates
        WHERE reuse_allowed = 1
        ORDER BY view_count DESC, updated_at DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    conn.close()

    return [
        {
            "video_id": video_id,
            "channel_id": channel_id,
            "title": title,
            "views": view_count,
            "verified": bool(verified),
            "license": license_name,
            "embeddable": bool(embeddable),
            "reuse_allowed": bool(reuse_allowed),
            "reuse_reason": reuse_reason,
            "source_url": source_url,
            "attribution": attribution,
        }
        for (
            video_id,
            channel_id,
            title,
            view_count,
            verified,
            license_name,
            embeddable,
            reuse_allowed,
            reuse_reason,
            source_url,
            attribution,
        ) in rows
    ]


if __name__ == "__main__":
    top = seed_and_verify(keywords=["vera", "dance", "shark", "mashup"], limit=100)
    print(f"Top candidates ready: {len(top)}")
    for item in top[:10]:
        print(f"  {item['video_id']} | views={item['views']} | {item['title']}")