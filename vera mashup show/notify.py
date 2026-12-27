"""Discord alerts for Sophie. Does nothing until DISCORD_WEBHOOK_URL is set."""

from __future__ import annotations

import logging
import os

import requests


def _send(message: str) -> bool:
    url = os.getenv("DISCORD_WEBHOOK_URL", "").strip()
    if not url:
        return False
    try:
        response = requests.post(
            url,
            json={"content": message, "allowed_mentions": {"parse": []}},
            timeout=5,
        )
        response.raise_for_status()
    except Exception as exc:
        # The webhook URL is a secret and request errors include it: log the type only.
        logging.getLogger(__name__).warning("Discord alert failed: %s", type(exc).__name__)
        return False
    return True


def _approval_link() -> str:
    domain = os.getenv("RAILWAY_PUBLIC_DOMAIN", "").strip()
    return f"\nhttps://{domain}/sophie/approval" if domain else ""


def draft_ready(card: dict) -> bool:
    if card["status"] == "pending_approval":
        message = f"Sophie: the draft for {card['show_date']} is ready for approval."
    else:
        message = f"Sophie: the draft for {card['show_date']} is blocked. {card['reason']}."
    return _send(message + _approval_link())


def draft_failed(show_date: str) -> bool:
    return _send(f"Sophie: could not create the draft for {show_date}. Check the Railway logs.")
