# Mashup Super Show (`show_stack`)

Web portfolio, asset-manifest guard, and automated mashup/episode pipeline for **Vera & The Girls** (`walterperrybenton-afk/mashup_super_show-`), featuring **Vera**, **Miko**, **Zara**, **Lola**, **Pippa**, and **Sable**, plus plushie promo segments for **Shark Shark** and **Hawkee**.

## Project Scope & Guardrails

- **Characters & Promos:** Vera, Miko, Zara, Lola, Pippa, and Sable; Shark Shark and Hawkee plushie spotlights.
- **Publishing Cadence:** Up to **3 daily episodes per platform** with an **8:00 PM** cutoff and **Sophie** escalation for stalled approvals or failed builds.
- **Bandwidth & Asset Source:** GIPHY and YouTube RSS asset workflows validated against `licensed_assets_manifest.json` within a **9.5 GB monthly data cap**.
- **Quota Discipline:** Candidate filtering via `rss_funnel.py` and `channels.txt` before spending YouTube API quota (100-call budget reference).

## Repository Layout

- `app.py` — Flask application serving `/portfolio`, health checks, and `/api/licenses`.
- `rss_funnel.py` — RSS candidate filtering workflow driven by `channels.txt`.
- `licensed_assets_manifest.json` — Tracked asset licensing and size manifest checked against the 9.5 GB cap.
- `tests/test_smoke.py` — `unittest` smoke suite validating core endpoints and manifest checks.

## Local Setup (Windows)

1. Run your local launcher or activate your Python environment inside the project folder (e.g., `C:\vera mashup show`).
2. Verify dependencies and smoke tests:
   ```bat
   python -m unittest discover -s tests -p "test_smoke.py"
