from __future__ import annotations

import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CREW_PATH = BASE_DIR / "crew_agents.json"


def load_crew() -> dict:
    return json.loads(CREW_PATH.read_text(encoding="utf-8"))


def build_director_runbook(plan: dict) -> dict:
    crew = load_crew()
    cues = []
    for segment in plan["segments"]:
        action = segment["action"]
        if action == "intro":
            cue = "Sophie opens with Vera's host hook and the show title."
        elif action == "dance":
            cue = (
                f"Call {segment['performer']} to the spotlight; "
                f"run {segment['choreography']['line']}"
            )
        elif action == "promo_corner":
            cue = "Hawkee and Shark Shark enter for the Prime Promo Corner."
        else:
            cue = "Close with the finale dance, stats update, vote reminder, and credits."
        cues.append(
            {
                "time": f"{segment['start_sec']}-{segment['end_sec']} sec",
                "action": action,
                "director_call": cue,
            }
        )

    return {
        "director": crew["director"],
        "assistants": crew["assistants"],
        "runbook": cues,
        "spotlight_girl": plan.get("spotlight_girl"),
        "spotlight_order": plan.get("spotlight_order", []),
        "show_status": plan.get("status"),
    }
