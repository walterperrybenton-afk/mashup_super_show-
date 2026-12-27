from __future__ import annotations
PORTFOLIO = {
    "brand": "Vera & The Girls",
    "project": "show_stack",
    "status": "Active",
    "characters": [
        {"name": "Vera", "role": "Lead"},
        {"name": "Miko", "role": "Core Cast"},
        {"name": "Zara", "role": "Core Cast"},
        {"name": "Lola", "role": "Core Cast"},
        {"name": "Pippa", "role": "Core Cast"},
        {"name": "Sable", "role": "Core Cast"},
    ],
    "plushie_promos": [
        {"name": "Shark Shark", "segment": "Stuffed-animal promo"},
        {"name": "Hawkee", "segment": "Fly CT hawk mascot promo"},
    ],
    "sections": [
        "Brand Overview",
        "Character Lineup",
        "Creative Direction",
        "Adventure Themes",
        "Outfit Swaps",
        "Content-Rotation Vault",
        "Daily Mashup Pipeline",
        "Plushie Promo Segments",
        "Deliverables & Approval Schedule",
    ],
    "pipeline": {
        "max_daily_episodes_per_platform": 3,
        "monthly_data_cap_gb": 9.5,
        "approval_card_cutoff": "8:00 PM",
        "escalation_contact": "Sophie",
    },
}


def get_portfolio() -> dict:
    """Return the Vera & The Girls portfolio dictionary."""
    return PORTFOLIO