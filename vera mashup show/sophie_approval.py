from __future__ import annotations

import json
import os
import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import notify
import rss_funnel
import show_plan

BASE_DIR = Path(__file__).resolve().parent
# On Railway the attached volume keeps drafts through restarts.
DATA_DIR = Path(os.getenv("RAILWAY_VOLUME_MOUNT_PATH") or BASE_DIR)
DB_PATH = DATA_DIR / "show_drafts.sqlite3"
APPROVAL_CARD_PATH = DATA_DIR / "approval_card.json"
# Show dates follow the show's own clock: 8 PM there is already tomorrow in UTC.
SHOW_TIMEZONE = ZoneInfo(os.getenv("SHOW_TIMEZONE") or "America/Chicago")
MAX_DRAFTS_PER_SHOW = 3


def _today() -> date:
    return datetime.now(SHOW_TIMEZONE).date()


def init_db(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS show_drafts (
            draft_id TEXT PRIMARY KEY,
            show_date TEXT NOT NULL,
            status TEXT NOT NULL,
            created_at TEXT NOT NULL,
            approved_at TEXT,
            plan_json TEXT NOT NULL
        )
        """
    )
    conn.commit()


def _draft_id(show_date: date, created_at: datetime) -> str:
    return f"{show_date.isoformat()}-{created_at.strftime('%H%M%S')}"


def _usable_drafts(show_date: date) -> list[dict]:
    """Pending or approved drafts for a show, newest first."""
    conn = sqlite3.connect(DB_PATH)
    init_db(conn)
    rows = conn.execute(
        """
        SELECT status, approved_at, plan_json FROM show_drafts
        WHERE show_date = ? AND status != 'blocked'
        ORDER BY created_at DESC
        """,
        (show_date.isoformat(),),
    ).fetchall()
    conn.close()
    cards = []
    for status, approved_at, plan_json in rows:
        card = {**json.loads(plan_json), "status": status}
        if approved_at:
            card["approved_at"] = approved_at
        cards.append(card)
    return cards


def generate_draft(show_date: date | None = None, once: bool = False) -> dict:
    """Create a draft. With once=True (the nightly job), a retry gets the existing one."""
    target_date = show_date or (_today() + timedelta(days=1))
    existing = _usable_drafts(target_date)
    if existing and (once or len(existing) >= MAX_DRAFTS_PER_SHOW):
        return existing[0]
    created_at = datetime.now(timezone.utc)
    draft_id = _draft_id(target_date, created_at)

    try:
        rss_funnel.seed_and_verify(
            keywords=["vera", "dance", "mashup", "viral"],
            limit=100,
        )
    except Exception:
        notify.draft_failed(target_date.isoformat())
        raise
    candidates = rss_funnel.get_reusable_candidates(limit=100)

    try:
        plan = show_plan.build_show_plan(candidates)
        status = "pending_approval"
        reason = ""
    except ValueError as exc:
        plan = {
            "status": "blocked",
            "duration_sec": 90,
            "segments": [],
        }
        status = "blocked"
        reason = str(exc)

    card = {
        "draft_id": draft_id,
        "show_date": target_date.isoformat(),
        "status": status,
        "created_at": created_at.isoformat(),
        "approval_cutoff": "8:00 PM",
        "reason": reason,
        "reuse_candidate_count": len(candidates),
        "plan": plan,
    }

    conn = sqlite3.connect(DB_PATH)
    init_db(conn)
    conn.execute(
        """
        INSERT INTO show_drafts
        (draft_id, show_date, status, created_at, approved_at, plan_json)
        VALUES (?, ?, ?, ?, NULL, ?)
        """,
        (
            draft_id,
            target_date.isoformat(),
            status,
            created_at.isoformat(),
            json.dumps(card),
        ),
    )
    conn.commit()
    conn.close()
    APPROVAL_CARD_PATH.write_text(json.dumps(card, indent=2), encoding="utf-8")
    notify.draft_ready(card)
    return card


def get_current_draft() -> dict:
    if not DB_PATH.exists():
        return {
            "status": "blocked",
            "reason": "No nightly draft has been generated",
            "show_date": (_today() + timedelta(days=1)).isoformat(),
        }

    conn = sqlite3.connect(DB_PATH)
    init_db(conn)
    row = conn.execute(
        """
        SELECT plan_json
        FROM show_drafts
        WHERE show_date >= ?
        ORDER BY created_at DESC
        LIMIT 1
        """,
        (_today().isoformat(),),
    ).fetchone()
    conn.close()
    if not row:
        return {
            "status": "blocked",
            "reason": "No draft exists for the next show",
            "show_date": (_today() + timedelta(days=1)).isoformat(),
        }
    return json.loads(row[0])


def draft_videos(card: dict) -> list[dict]:
    """Every distinct video the draft would show."""
    plan = card.get("plan", {})
    videos = {}
    for part in plan.get("segments", []) + plan.get("cross_platform_dance_mix", []):
        video = part.get("video")
        if video:
            videos[video["video_id"]] = video
    return list(videos.values())


def approve_draft(draft_id: str) -> dict:
    conn = sqlite3.connect(DB_PATH)
    init_db(conn)
    row = conn.execute(
        "SELECT status, plan_json FROM show_drafts WHERE draft_id = ?",
        (draft_id,),
    ).fetchone()
    if not row:
        conn.close()
        raise LookupError("Draft not found")
    if row[0] != "pending_approval":
        conn.close()
        raise ValueError("Only pending drafts can be approved")

    # A license can change after the draft was made, so check again. Fail closed.
    try:
        failed = rss_funnel.failing_videos(
            [video["video_id"] for video in draft_videos(json.loads(row[1]))]
        )
    except Exception:
        # Request errors can carry the YouTube key in their URL, so drop the cause.
        conn.close()
        raise ValueError("Could not re-check licenses with YouTube, so nothing was approved") from None
    if failed:
        conn.close()
        raise ValueError("No longer reusable: " + ", ".join(failed))

    approved_at = datetime.now(timezone.utc).isoformat()
    card = json.loads(row[1])
    card["status"] = "approved"
    card["approved_at"] = approved_at
    conn.execute(
        "UPDATE show_drafts SET status = 'approved', approved_at = ?, plan_json = ? WHERE draft_id = ?",
        (approved_at, json.dumps(card), draft_id),
    )
    conn.commit()
    conn.close()

    APPROVAL_CARD_PATH.write_text(json.dumps(card, indent=2), encoding="utf-8")
    return card


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Sophie nightly show draft")
    parser.add_argument("action", choices=["generate", "approve"])
    parser.add_argument("--draft-id")
    args = parser.parse_args()

    if args.action == "generate":
        card = generate_draft()
        print(f"{card['status']} {card['draft_id']}")
        return 0
    if not args.draft_id:
        parser.error("--draft-id is required")
    card = approve_draft(args.draft_id)
    print(f"approved {card['draft_id']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
