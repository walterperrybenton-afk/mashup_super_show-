from __future__ import annotations

from portfolio_data import get_portfolio

PLATFORM_CAST = {
    "youtube": "Pippa",
    "twitch": "Miko",
    "x": "Zara",
    "instagram": "Lola",
    "reddit": "Sable",
}

PLATFORM_DANCE_LINES = {
    "youtube": "Pippa taps the play button, counts down, and launches the clip.",
    "twitch": "Miko drops the controller, gasps, and bounces into the dance.",
    "x": "Zara freezes the phone scroll, raises an eyebrow, and snaps the transition.",
    "instagram": "Lola flips her hair and opens the fashion/lifestyle beat.",
    "reddit": "Sable reveals the magnifying glass and stamps the source check.",
}


def _validate_reusable(candidates: list[dict]) -> list[dict]:
    reusable = [candidate for candidate in candidates if candidate.get("reuse_allowed") is True]
    if len(reusable) != len(candidates):
        raise ValueError("Every show video must be reuse-approved")
    if not reusable:
        raise ValueError("No reuse-approved videos are available")
    return reusable


def build_show_plan(
    candidates: list[dict],
    duration_sec: int = 90,
    stats: dict[str, dict[str, int]] | None = None,
    current_leader: str | None = None,
    rotation_index: int = 0,
) -> dict:
    reusable = _validate_reusable(candidates)
    portfolio = get_portfolio()
    girls = [character["name"] for character in portfolio["characters"]]
    spotlight_girl = _resolve_spotlight(
        girls,
        stats or {},
        current_leader,
        rotation_index,
    )
    spotlight_order = [spotlight_girl, *[girl for girl in girls if girl != spotlight_girl]]
    intro_end = 8
    dance_end = 60
    promo_end = 75

    if duration_sec < promo_end:
        raise ValueError("Show duration must be at least 75 seconds")

    intro = {
        "id": "intro",
        "start_sec": 0,
        "end_sec": intro_end,
        "action": "intro",
        "on_time": True,
        "video": reusable[0],
    }

    dance_duration = dance_end - intro_end
    dance_segments = []
    for index, girl in enumerate(spotlight_order):
        start = intro_end + (dance_duration * index / len(girls))
        end = intro_end + (dance_duration * (index + 1) / len(girls))
        dance_segments.append(
            {
                "id": f"dance_{index + 1}",
                "start_sec": round(start, 2),
                "end_sec": round(end, 2),
                "action": "dance",
                "performer": girl,
                "spotlight": girl == spotlight_girl,
                "video": reusable[index % len(reusable)],
                "choreography": _dance_choreography(girl, index),
            }
        )

    promo_corner = {
        "id": "promo_corner",
        "start_sec": dance_end,
        "end_sec": promo_end,
        "action": "promo_corner",
        "required": True,
        "hosts": ["Hawkee", "Shark Shark"],
        "snippet": "Prime Promo Corner",
    }

    outro = {
        "id": "outro",
        "start_sec": promo_end,
        "end_sec": duration_sec,
        "action": "outro",
        "on_time": True,
        "video": reusable[-1],
    }

    return {
        "status": "ready",
        "duration_sec": duration_sec,
        "approval_cutoff": portfolio["pipeline"]["approval_card_cutoff"],
        "segments": [intro, *dance_segments, promo_corner, outro],
        "promo_corner_required": True,
        "reuse_policy": "creative_common_public_embeddable",
        "spotlight_girl": spotlight_girl,
        "spotlight_order": spotlight_order,
        "platform_cast": PLATFORM_CAST,
        "cross_platform_dance_mix": _cross_platform_dance_mix(reusable),
    }


def _resolve_spotlight(
    girls: list[str],
    stats: dict[str, dict[str, int]],
    current_leader: str | None,
    rotation_index: int,
) -> str:
    if stats:
        scores = {
            girl: int(stats.get(girl, {}).get("views", 0))
            + int(stats.get(girl, {}).get("votes", 0))
            for girl in girls
        }
        top_score = max(scores.values())
        leaders = [girl for girl in girls if scores[girl] == top_score]
        if current_leader in leaders:
            return current_leader
        if len(leaders) == 1:
            return leaders[0]
        return leaders[rotation_index % len(leaders)]
    return girls[rotation_index % len(girls)]


def _dance_choreography(girl: str, index: int) -> dict:
    platform = next(
        (name for name, cast_member in PLATFORM_CAST.items() if cast_member == girl),
        "youtube",
    )
    return {
        "beat_bpm": 128,
        "platform": platform,
        "line": PLATFORM_DANCE_LINES.get(platform, "Vera twirls and points to the punchline."),
        "mix_in": "cross-platform handoff",
        "mix_out": "Halftime Shuffle" if index % 2 == 0 else "platform snap",
    }


def _cross_platform_dance_mix(reusable: list[dict]) -> list[dict]:
    mix = []
    platforms = list(PLATFORM_CAST)
    for index, platform in enumerate(platforms):
        mix.append(
            {
                "from_platform": platform,
                "to_platform": platforms[(index + 1) % len(platforms)],
                "performer": PLATFORM_CAST[platform],
                "handoff": "beat-locked cross-platform dance mix",
                "video": reusable[index % len(reusable)],
            }
        )
    return mix
