from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import secret_lockbox

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "credential_cards.sqlite3"

PLATFORM_SPECS = {
    "youtube": {
        "label": "YouTube",
        "login_url": "https://accounts.google.com/signin/v2/identifier?service=youtube",
        "verify_url": "https://www.youtube.com/",
        "secret_name": "YOUTUBE_ACCOUNT_PASSWORD",
    },
    "twitch": {
        "label": "Twitch",
        "login_url": "https://www.twitch.tv/login",
        "verify_url": "https://www.twitch.tv/",
        "secret_name": "TWITCH_ACCOUNT_PASSWORD",
    },
    "instagram": {
        "label": "Instagram",
        "login_url": "https://www.instagram.com/accounts/login/",
        "verify_url": "https://www.instagram.com/",
        "secret_name": "INSTAGRAM_ACCOUNT_PASSWORD",
    },
    "facebook": {
        "label": "Facebook",
        "login_url": "https://www.facebook.com/login/",
        "verify_url": "https://www.facebook.com/",
        "secret_name": "FACEBOOK_ACCOUNT_PASSWORD",
    },
    "x": {
        "label": "X",
        "login_url": "https://x.com/i/flow/login",
        "verify_url": "https://x.com/home",
        "secret_name": "X_ACCOUNT_PASSWORD",
    },
    "reddit": {
        "label": "Reddit",
        "login_url": "https://www.reddit.com/login/",
        "verify_url": "https://www.reddit.com/",
        "secret_name": "REDDIT_ACCOUNT_PASSWORD",
    },
}


def init_db(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS credential_cards (
            platform TEXT PRIMARY KEY,
            label TEXT NOT NULL,
            username TEXT NOT NULL DEFAULT '',
            secret_name TEXT NOT NULL,
            authorized INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'not_configured',
            verified_at TEXT,
            updated_at TEXT NOT NULL
        )
        """
    )
    conn.commit()


def save_card(platform: str, username: str, password: str) -> dict:
    spec = PLATFORM_SPECS.get(platform)
    if not spec:
        raise ValueError("Unknown platform")
    if not username or not password:
        raise ValueError("Username and password are required")

    secret_lockbox.set_secret(spec["secret_name"], password)
    now = datetime.now(timezone.utc).isoformat()
    conn = sqlite3.connect(DB_PATH)
    init_db(conn)
    conn.execute(
        """
        INSERT INTO credential_cards
        (platform, label, username, secret_name, authorized, status, verified_at, updated_at)
        VALUES (?, ?, ?, ?, 0, 'configured', NULL, ?)
        ON CONFLICT(platform) DO UPDATE SET
            label = excluded.label,
            username = excluded.username,
            secret_name = excluded.secret_name,
            authorized = 0,
            status = 'configured',
            verified_at = NULL,
            updated_at = excluded.updated_at
        """,
        (platform, spec["label"], username, spec["secret_name"], now),
    )
    conn.commit()
    conn.close()
    return get_card(platform)


def authorize_card(platform: str) -> dict:
    if platform not in PLATFORM_SPECS:
        raise ValueError("Unknown platform")
    now = datetime.now(timezone.utc).isoformat()
    conn = sqlite3.connect(DB_PATH)
    init_db(conn)
    cur = conn.execute(
        """
        UPDATE credential_cards
        SET authorized = 1, status = 'authorized', updated_at = ?
        WHERE platform = ?
        """,
        (now, platform),
    )
    if cur.rowcount == 0:
        conn.close()
        raise LookupError("Credential card is not configured")
    conn.commit()
    conn.close()
    return get_card(platform)


def mark_verification(platform: str, status: str, verified: bool) -> dict:
    now = datetime.now(timezone.utc).isoformat()
    conn = sqlite3.connect(DB_PATH)
    init_db(conn)
    conn.execute(
        """
        UPDATE credential_cards
        SET status = ?, verified_at = ?, updated_at = ?
        WHERE platform = ?
        """,
        (status, now if verified else None, now, platform),
    )
    conn.commit()
    conn.close()
    return get_card(platform)


def get_card(platform: str) -> dict:
    conn = sqlite3.connect(DB_PATH)
    init_db(conn)
    row = conn.execute(
        """
        SELECT platform, label, username, secret_name, authorized, status,
               verified_at, updated_at
        FROM credential_cards
        WHERE platform = ?
        """,
        (platform,),
    ).fetchone()
    conn.close()
    if not row:
        spec = PLATFORM_SPECS[platform]
        return {
            "platform": platform,
            "label": spec["label"],
            "username": "",
            "secret_name": spec["secret_name"],
            "authorized": False,
            "status": "not_configured",
            "verified_at": None,
            "updated_at": None,
            "secret_present": False,
        }
    return {
        "platform": row[0],
        "label": row[1],
        "username": row[2],
        "secret_name": row[3],
        "authorized": bool(row[4]),
        "status": row[5],
        "verified_at": row[6],
        "updated_at": row[7],
        "secret_present": secret_lockbox.has_secret(row[3]),
    }


def get_cards() -> list[dict]:
    return [get_card(platform) for platform in PLATFORM_SPECS]
