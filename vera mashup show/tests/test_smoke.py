from __future__ import annotations


import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import app as show_app
import api_hunter
import auto_license_fetcher
import handle_registry
import notify
import portfolio_data
import rss_funnel
import secret_lockbox
import show_plan
import sophie_approval
import show_director


class PortfolioSmokeTests(unittest.TestCase):
    def test_get_portfolio_returns_dict(self) -> None:
        data = portfolio_data.get_portfolio()
        self.assertIsInstance(data, dict)
        self.assertEqual(data.get("brand"), "Vera & The Girls")

    def test_has_six_characters(self) -> None:
        data = portfolio_data.get_portfolio()
        characters = data.get("characters", [])
        self.assertEqual(len(characters), 6)
        names = [c["name"] for c in characters]
        self.assertEqual(names, ["Vera", "Miko", "Zara", "Lola", "Pippa", "Sable"])

    def test_has_nine_sections(self) -> None:
        data = portfolio_data.get_portfolio()
        sections = data.get("sections", [])
        self.assertEqual(len(sections), 9)

    def test_plushie_promos(self) -> None:
        data = portfolio_data.get_portfolio()
        promos = data.get("plushie_promos", [])
        self.assertEqual(len(promos), 2)
        names = [p["name"] for p in promos]
        self.assertEqual(names, ["Shark Shark", "Hawkee"])

    def test_pipeline_settings(self) -> None:
        data = portfolio_data.get_portfolio()
        pipeline = data.get("pipeline", {})
        self.assertIsInstance(pipeline, dict)
        self.assertEqual(pipeline.get("max_daily_episodes_per_platform"), 3)
        self.assertEqual(pipeline.get("monthly_data_cap_gb"), 9.5)
        self.assertEqual(pipeline.get("approval_card_cutoff"), "8:00 PM")
        self.assertEqual(pipeline.get("escalation_contact"), "Sophie")


class FlaskRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        show_app.app.config["TESTING"] = True
        self.client = show_app.app.test_client()

    def test_public_approval_needs_the_token(self) -> None:
        env = {"RAILWAY_ENVIRONMENT": "production", "SOPHIE_APPROVAL_TOKEN": "right"}
        with (
            patch.dict("os.environ", env),
            patch.object(sophie_approval, "approve_draft", return_value={"status": "approved"}),
        ):
            for body in ({"draft_id": "d"}, {"draft_id": "d", "token": "wrong"}, ["right"]):
                resp = self.client.post("/api/sophie/approve", json=body)
                self.assertEqual(resp.status_code, 403)
            ok = self.client.post("/api/sophie/approve", json={"draft_id": "d", "token": "right"})
            self.assertEqual(ok.status_code, 200)
            other = self.client.post("/api/sophie/credentials", json={"token": "right"})
            self.assertEqual(other.status_code, 403)

        env["SOPHIE_APPROVAL_TOKEN"] = ""
        with patch.dict("os.environ", env):
            resp = self.client.post("/api/sophie/approve", json={"draft_id": "d", "token": ""})
            self.assertEqual(resp.status_code, 403)

    def test_public_draft_creation_needs_the_token(self) -> None:
        env = {"RAILWAY_ENVIRONMENT": "production", "SOPHIE_APPROVAL_TOKEN": "right"}
        with (
            patch.dict("os.environ", env),
            patch.object(sophie_approval, "generate_draft", return_value={"status": "blocked"}),
        ):
            denied = self.client.post("/api/sophie/generate", json={"token": "wrong"})
            self.assertEqual(denied.status_code, 403)
            ok = self.client.post("/api/sophie/generate", json={"token": "right"})
            self.assertEqual(ok.status_code, 200)

    def test_health_route(self) -> None:
        resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json(), {"status": "ok"})

    def test_api_portfolio_route(self) -> None:
        resp = self.client.get("/api/portfolio")
        self.assertEqual(resp.status_code, 200)
        payload = resp.get_json()
        self.assertEqual(payload.get("brand"), "Vera & The Girls")
        self.assertEqual(len(payload.get("characters", [])), 6)

    def test_portfolio_html_route(self) -> None:
        resp = self.client.get("/portfolio")
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)
        self.assertIn("Vera &amp; The Girls", html)
        self.assertIn("Shark Shark", html)
        self.assertIn("Hawkee", html)

    def test_top_handles_registry_and_api(self) -> None:
        registry = handle_registry.load_registry()
        self.assertEqual(len(registry["handles"]), 100)
        for platform in ("youtube", "instagram", "x", "facebook_reels"):
            entries = handle_registry.get_handles(platform=platform)
            self.assertEqual(len(entries), 25)

        compact = self.client.get("/api/top-handles?platform=youtube&limit=3&compact=1")
        self.assertEqual(compact.status_code, 200)
        self.assertEqual(compact.get_json(), ["@MrBeast", "@tseries", "@CoComelon"])

        search = self.client.get("/api/top-handles?q=cristiano&limit=10")
        self.assertEqual(search.status_code, 200)
        self.assertGreaterEqual(search.get_json()["count"], 1)

    def test_sophie_api_inventory_route(self) -> None:
        with patch.object(
            api_hunter,
            "scan_registry",
            return_value={
                "sources": [
                    {"name": "YouTube RSS", "status": "ready"},
                    {"name": "YouTube Data API", "status": "key_missing"},
                ],
                "archived": [{"name": "TikTok API", "status": "archived"}],
            },
        ):
            resp = self.client.get("/api/sophie/api-inventory")
        self.assertEqual(resp.status_code, 200)
        payload = resp.get_json()
        self.assertEqual(payload["sources"][0]["status"], "ready")
        self.assertEqual(payload["archived"][0]["name"], "TikTok API")

    def test_licenses_route_fails_closed(self) -> None:
        resp = self.client.get("/api/licenses")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["count"], 0)
        self.assertEqual(resp.get_json()["assets"], [])

    def test_show_plan_route_returns_timed_show(self) -> None:
        candidates = [
            {
                "video_id": "reuse_1",
                "reuse_allowed": True,
                "source_url": "https://www.youtube.com/watch?v=reuse_1",
                "attribution": "Creator - First",
            }
        ]
        with patch.object(
            show_app.rss_funnel,
            "get_reusable_candidates",
            return_value=candidates,
        ):
            resp = self.client.get("/api/show-plan")

        self.assertEqual(resp.status_code, 200)
        plan = resp.get_json()
        self.assertEqual(plan["segments"][0]["action"], "intro")
        self.assertEqual(plan["segments"][-1]["action"], "outro")
        promo = next(
            segment
            for segment in plan["segments"]
            if segment["action"] == "promo_corner"
        )
        self.assertEqual(promo["hosts"], ["Hawkee", "Shark Shark"])

    def test_primo_preview_route(self) -> None:
        resp = self.client.get("/primo-preview")
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)
        self.assertIn("Primo Promo Corner", html)
        self.assertIn("Hawkee", html)
        self.assertIn("Shark Shark", html)


class LicensePolicyTests(unittest.TestCase):
    def test_manifest_only_returns_explicitly_approved_assets(self) -> None:
        manifest = {
            "assets": [
                {"id": "approved", "status": "approved", "reuse_allowed": True},
                {"id": "pending", "status": "needs_license_check", "reuse_allowed": False},
            ]
        }
        with patch.object(auto_license_fetcher, "load_manifest", return_value=manifest):
            reusable = auto_license_fetcher.get_reusable_assets()
        self.assertEqual([asset["id"] for asset in reusable], ["approved"])

    def test_data_budget_never_exceeds_hard_cap(self) -> None:
        manifest = {"total_mb": 9.79 * 1024}
        with patch.object(auto_license_fetcher, "load_manifest", return_value=manifest):
            budget = auto_license_fetcher.get_data_budget()
        self.assertEqual(budget["hard_cap_mb"], 9.8 * 1024)
        self.assertFalse(budget["over_hard_cap"])
        self.assertTrue(budget["over_soft_cap"])


class APIHunterTests(unittest.TestCase):
    def test_registry_has_working_and_archived_sources(self) -> None:
        registry = api_hunter.load_registry()
        names = {source["name"] for source in registry["sources"]}
        self.assertIn("YouTube Data API", names)
        self.assertIn("Twitch Helix", names)
        self.assertIn("Instagram Graph API", names)
        self.assertIn("X API", names)
        self.assertIn("Reddit API", names)
        archived = {source["name"] for source in registry["archived"]}
        self.assertIn("TikTok API", archived)
        self.assertIn("Rumble API", archived)

    def test_secret_lockbox_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            lockbox_path = Path(temp_dir) / "secrets.dpapi"
            with patch.object(secret_lockbox, "LOCKBOX_PATH", lockbox_path):
                secret_lockbox.set_secret("TEST_SECRET", "test-value")
                self.assertTrue(secret_lockbox.has_secret("TEST_SECRET"))
                self.assertEqual(secret_lockbox.get_secret("TEST_SECRET"), "test-value")
                self.assertTrue(secret_lockbox.delete_secret("TEST_SECRET"))
                self.assertFalse(secret_lockbox.has_secret("TEST_SECRET"))


class SophieApprovalTests(unittest.TestCase):
    def test_draft_generation_and_approval(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "drafts.sqlite3"
            card_path = Path(temp_dir) / "card.json"
            candidates = [
                {
                    "video_id": "reuse_1",
                    "reuse_allowed": True,
                    "source_url": "https://www.youtube.com/watch?v=reuse_1",
                    "attribution": "Creator - First",
                }
            ]
            with (
                patch.object(sophie_approval, "DB_PATH", db_path),
                patch.object(sophie_approval, "APPROVAL_CARD_PATH", card_path),
                patch.object(rss_funnel, "seed_and_verify", return_value=[]),
                patch.object(rss_funnel, "get_reusable_candidates", return_value=candidates),
            ):
                card = sophie_approval.generate_draft(date(2026, 12, 27))
                self.assertEqual(card["status"], "pending_approval")
                for failing in (
                    patch.object(rss_funnel, "failing_videos", return_value=["reuse_1"]),
                    patch.object(rss_funnel, "failing_videos", side_effect=RuntimeError),
                ):
                    with failing, self.assertRaises(ValueError):
                        sophie_approval.approve_draft(card["draft_id"])
                with patch.object(rss_funnel, "failing_videos", return_value=[]):
                    approved = sophie_approval.approve_draft(card["draft_id"])
                self.assertEqual(approved["status"], "approved")
                self.assertEqual(sophie_approval.get_current_draft()["status"], "approved")

                retry = sophie_approval.generate_draft(date(2026, 12, 27), once=True)
                self.assertEqual(retry["draft_id"], card["draft_id"])
                self.assertEqual(retry["status"], "approved")


class NotifyTests(unittest.TestCase):
    def test_alert_is_skipped_without_a_webhook(self) -> None:
        with patch.dict("os.environ", {"DISCORD_WEBHOOK_URL": ""}), patch.object(notify.requests, "post") as post:
            self.assertFalse(notify.draft_failed("2026-12-28"))
        post.assert_not_called()

    def test_failed_alert_does_not_raise_or_log_the_webhook(self) -> None:
        url = "https://discord.invalid/api/webhooks/private"
        with (
            patch.dict("os.environ", {"DISCORD_WEBHOOK_URL": url}),
            patch.object(notify.requests, "post", side_effect=ConnectionError(url)),
            self.assertLogs("notify", level="WARNING") as logs,
        ):
            self.assertFalse(notify.draft_ready({"status": "pending_approval", "show_date": "2026-12-28"}))
        self.assertNotIn(url, "".join(logs.output))


class DirectorTests(unittest.TestCase):
    def test_sophie_runbook_names_all_crew_agents(self) -> None:
        candidates = [
            {"video_id": "reuse_1", "reuse_allowed": True},
            {"video_id": "reuse_2", "reuse_allowed": True},
        ]
        plan = show_plan.build_show_plan(candidates)
        runbook = show_director.build_director_runbook(plan)
        self.assertEqual(runbook["director"]["name"], "Sophie")
        positions = {agent["position"] for agent in runbook["assistants"]}
        self.assertIn("Camera Director", positions)
        self.assertIn("Lighting Director", positions)
        self.assertIn("Audio Director", positions)
        self.assertIn("Stage Manager", positions)


class YouTubeReuseTests(unittest.TestCase):
    def test_missing_api_key_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "youtube.db"
            with (
                patch.object(rss_funnel, "DB_PATH", db_path),
                patch.object(rss_funnel, "API_KEY", ""),
                patch.object(
                    rss_funnel,
                    "fetch_rss_ids",
                    return_value=[("unverified", "UC1", "Unverified")],
                ),
            ):
                candidates = rss_funnel.seed_and_verify(keywords=["unverified"], limit=10)

            self.assertEqual(candidates, [])
            conn = rss_funnel.sqlite3.connect(db_path)
            reuse_allowed = conn.execute(
                "SELECT reuse_allowed FROM candidates WHERE video_id = ?",
                ("unverified",),
            ).fetchone()[0]
            conn.close()
            self.assertEqual(reuse_allowed, 0)

    def test_only_creative_commons_videos_are_returned(self) -> None:
        class FakeResponse:
            def raise_for_status(self) -> None:
                return None

            def json(self) -> dict:
                return {
                    "items": [
                        {
                            "id": "reuse_ok",
                            "snippet": {"title": "Reusable", "channelTitle": "Reuse Channel"},
                            "statistics": {"viewCount": "100"},
                            "status": {
                                "license": "creativeCommon",
                                "privacyStatus": "public",
                                "embeddable": True,
                            },
                        },
                        {
                            "id": "reuse_no",
                            "snippet": {"title": "Standard", "channelTitle": "Standard Channel"},
                            "statistics": {"viewCount": "200"},
                            "status": {
                                "license": "youtube",
                                "privacyStatus": "public",
                                "embeddable": True,
                            },
                        },
                    ]
                }

        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "youtube.db"
            with (
                patch.object(rss_funnel, "DB_PATH", db_path),
                patch.object(rss_funnel, "API_KEY", "test-key"),
                patch.object(
                    rss_funnel,
                    "fetch_rss_ids",
                    return_value=[
                        ("reuse_ok", "UC1", "Reusable"),
                        ("reuse_no", "UC1", "Standard"),
                    ],
                ),
                patch.object(rss_funnel.requests, "get", return_value=FakeResponse()),
            ):
                candidates = rss_funnel.seed_and_verify(keywords=["reuse"], limit=10)

            self.assertEqual(len(candidates), 1)
            self.assertEqual(candidates[0]["video_id"], "reuse_ok")
            self.assertTrue(candidates[0]["reuse_allowed"])
            self.assertEqual(candidates[0]["license"], "creativeCommon")

            conn = rss_funnel.sqlite3.connect(db_path)
            blocked = conn.execute(
                "SELECT reuse_allowed, reuse_reason FROM candidates WHERE video_id = ?",
                ("reuse_no",),
            ).fetchone()
            conn.close()
            self.assertEqual(blocked[0], 0)
            self.assertIn("creativeCommon", blocked[1])


class ShowPlanTests(unittest.TestCase):
    def test_show_plan_has_timed_intro_outro_and_required_promo_corner(self) -> None:
        candidates = [
            {
                "video_id": "reuse_1",
                "reuse_allowed": True,
                "source_url": "https://www.youtube.com/watch?v=reuse_1",
                "attribution": "Creator - First",
            },
            {
                "video_id": "reuse_2",
                "reuse_allowed": True,
                "source_url": "https://www.youtube.com/watch?v=reuse_2",
                "attribution": "Creator - Second",
            },
        ]
        plan = show_plan.build_show_plan(candidates)
        segments = plan["segments"]

        self.assertEqual(segments[0]["action"], "intro")
        self.assertEqual(segments[0]["start_sec"], 0)
        self.assertEqual(segments[0]["end_sec"], 8)
        self.assertEqual(segments[-1]["action"], "outro")
        self.assertEqual(segments[-1]["start_sec"], 75)
        self.assertEqual(segments[-1]["end_sec"], 90)

        promo = next(segment for segment in segments if segment["action"] == "promo_corner")
        self.assertTrue(promo["required"])
        self.assertEqual(promo["hosts"], ["Hawkee", "Shark Shark"])
        self.assertEqual(promo["start_sec"], 60)
        self.assertEqual(promo["end_sec"], 75)

        dance_segments = [segment for segment in segments if segment["action"] == "dance"]
        self.assertEqual(len(dance_segments), 6)
        self.assertEqual(
            [segment["performer"] for segment in dance_segments],
            ["Vera", "Miko", "Zara", "Lola", "Pippa", "Sable"],
        )
        self.assertTrue(
            all(segment["video"]["reuse_allowed"] for segment in dance_segments)
        )

    def test_show_plan_rejects_unapproved_video(self) -> None:
        with self.assertRaises(ValueError):
            show_plan.build_show_plan(
                [
                    {"video_id": "approved", "reuse_allowed": True},
                    {"video_id": "blocked", "reuse_allowed": False},
                ]
            )

    def test_new_leader_moves_to_front_and_ties_rotate_fairly(self) -> None:
        candidates = [
            {"video_id": "reuse_1", "reuse_allowed": True},
            {"video_id": "reuse_2", "reuse_allowed": True},
        ]
        stats = {
            "Vera": {"views": 100, "votes": 0},
            "Miko": {"views": 120, "votes": 0},
            "Zara": {"views": 0, "votes": 0},
            "Lola": {"views": 0, "votes": 0},
            "Pippa": {"views": 0, "votes": 0},
            "Sable": {"views": 0, "votes": 0},
        }
        plan = show_plan.build_show_plan(
            candidates,
            stats=stats,
            current_leader="Vera",
        )
        self.assertEqual(plan["spotlight_girl"], "Miko")
        self.assertEqual(plan["spotlight_order"][0], "Miko")

        tie_stats = {
            girl: {"views": 10, "votes": 0}
            for girl in ["Vera", "Miko", "Zara", "Lola", "Pippa", "Sable"]
        }
        first = show_plan.build_show_plan(candidates, stats=tie_stats, rotation_index=0)
        second = show_plan.build_show_plan(candidates, stats=tie_stats, rotation_index=1)
        self.assertNotEqual(first["spotlight_girl"], second["spotlight_girl"])
        self.assertEqual(
            set(first["spotlight_order"]),
            {"Vera", "Miko", "Zara", "Lola", "Pippa", "Sable"},
        )

    def test_platform_dance_mix_includes_all_five_sources(self) -> None:
        candidates = [
            {"video_id": "reuse_1", "reuse_allowed": True},
            {"video_id": "reuse_2", "reuse_allowed": True},
        ]
        plan = show_plan.build_show_plan(candidates)
        mixes = plan["cross_platform_dance_mix"]
        self.assertEqual(
            {mix["from_platform"] for mix in mixes},
            {"youtube", "twitch", "x", "instagram", "reddit"},
        )
        self.assertTrue(
            all(mix["handoff"] == "beat-locked cross-platform dance mix" for mix in mixes)
        )
