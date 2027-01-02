"""Offline unit tests for 09-StackPulse (#27) detector, robots.txt politeness, diffs, and offline MCP."""

from __future__ import annotations

import json
import socket
import ssl
import sys
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import collector  # noqa: E402
import detector  # noqa: E402
import mcp_server  # noqa: E402


class TestStackPulse(unittest.TestCase):
    def test_robots_politeness_blocks_disallowed_paths(self) -> None:
        robots = "User-agent: *\nDisallow: /pricing\nAllow: /\n"
        self.assertTrue(detector.is_robots_allowed(robots, "/"))
        self.assertFalse(detector.is_robots_allowed(robots, "/pricing"))
        robots_all = "User-agent: *\nDisallow: /\n"
        self.assertFalse(detector.is_robots_allowed(robots_all, "/"))

    def test_detect_stack_and_pricing_diff(self) -> None:
        hdrs = {"server": "cloudflare", "x-vercel-id": "iad1::abc"}
        html = '<script src="/_next/static/app.js"></script><script src="https://js.stripe.com/v3/"></script><a href="/llms.txt">llms</a>'
        pricing = "<div>Starter Free plan</div><div>Pro $29/mo</div><div>Scale $99/mo</div><div>Enterprise</div>"
        res = detector.detect_stack(hdrs, html, pricing)
        self.assertIn("Cloudflare", res["tech_stack"])
        self.assertIn("Next.js", res["tech_stack"])
        self.assertIn("Stripe", res["payment_gateways"])
        self.assertTrue(res["ai_signals"]["mentions_llms_txt"])
        self.assertIn("$29/mo", res["price_points"])
        self.assertIn("$99/mo", res["price_points"])

        prev = {"tech_stack": ["Cloudflare", "Next.js", "Stripe"], "payment_gateways": ["Stripe"], "price_points": ["$19/mo", "$99/mo"]}
        curr = {"domain": "demo.ai", "category": "ai_app", "tech_stack": ["Cloudflare", "Next.js", "Stripe", "PostHog"], "payment_gateways": ["Stripe"], "price_points": ["$29/mo", "$99/mo"]}
        diff = detector.compute_site_diff(prev, curr, "2026-12-24")
        self.assertIsNotNone(diff)
        self.assertEqual(diff["tech_added"], ["PostHog"])
        self.assertEqual(diff["prices_added"], ["$29/mo"])
        self.assertEqual(diff["prices_removed"], ["$19/mo"])

    def test_hard_cap_and_offline_mcp(self) -> None:
        self.assertLessEqual(collector.MAX_SITES_HARD_CAP, 1000)
        seeds = json.loads((HERE / "seeds.json").read_text(encoding="utf-8"))
        self.assertLessEqual(len(seeds["domains"]), 1000)

        init = mcp_server.handle_rpc({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        self.assertEqual(init["result"]["serverInfo"]["name"], "stackpulse-static-telemetry")
        tools = mcp_server.handle_rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        names = {t["name"] for t in tools["result"]["tools"]}
        self.assertIn("stackpulse_lookup_site", names)
        self.assertIn("stackpulse_recent_diffs", names)

    def test_classify_fetch_error_categories(self) -> None:
        self.assertEqual(collector._classify_fetch_error(TimeoutError("read timed out"))[0], "timeout")
        self.assertEqual(collector._classify_fetch_error(urllib.error.URLError(socket.timeout("timed out")))[0], "timeout")
        self.assertEqual(collector._classify_fetch_error(ssl.SSLCertVerificationError("cert failed"))[0], "tls_error")
        self.assertEqual(collector._classify_fetch_error(urllib.error.URLError(ssl.SSLError("SSL handshake failed")))[0], "tls_error")
        self.assertEqual(collector._classify_fetch_error(urllib.error.URLError(ConnectionRefusedError("refused")))[0], "conn_error")
        http_err = urllib.error.HTTPError("https://example.com/", 503, "Service Unavailable", None, None)
        try:
            self.assertEqual(collector._classify_fetch_error(http_err)[0], "http_status")
        finally:
            http_err.close()

    def test_retry_recovers_transient_error_and_unreachable_emits_reason_without_false_diff(self) -> None:
        calls = {"n": 0}

        class _FakeResp:
            status = 200
            headers = {"Server": "cloudflare"}

            def read(self, _n: int) -> bytes:
                return b"<html><body>Pro $29/mo</body></html>"

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        class _FlakyOpener:
            def open(self, _req, timeout=8):
                calls["n"] += 1
                if calls["n"] == 1:
                    raise TimeoutError("transient timeout")
                return _FakeResp()

        with mock.patch.object(collector, "_build_openers", return_value=[_FlakyOpener()]):
            st, hdrs, body, reason, err = collector._fetch_http_detailed("https://demo.ai/", timeout=2, retries=1, retry_delay=0)
        self.assertEqual(st, 200)
        self.assertEqual(hdrs.get("server"), "cloudflare")
        self.assertIn("$29/mo", body)
        self.assertIsNone(reason)
        self.assertIsNone(err)
        self.assertEqual(calls["n"], 2)

        def _fake_fetch(url: str, timeout: int = 8, retries: int = 1, retry_delay: float = 0.35):
            if url.endswith("/robots.txt"):
                return 200, {}, "User-agent: *\nAllow: /\n", None, None
            return None, {}, "", "tls_error", "SSLError: handshake failure"

        with mock.patch.object(collector, "_fetch_http_detailed", side_effect=_fake_fetch):
            rec = collector.probe_domain({"domain": "neon.tech", "category": "data_infra"})
        self.assertFalse(rec["reachable"])
        self.assertEqual(rec["reason"], "tls_error")
        self.assertIn("handshake failure", rec["fetch_error"])
        # Unreachable records are skipped in diffing, so no false removal diff is generated
        self.assertEqual(rec["price_points"], [])

    def test_extract_price_points_filters_dynamic_micro_fragments(self) -> None:
        html_doc = (
            "<div>Compute from $0.13 and $0.60 or $1.50 per run; slider $6 $7 $8 vs $10 $12</div>"
            "<div>Starter $19/mo (only $19 billed monthly) · Scale $199/mo · Pro $20</div>"
        )
        prices = detector.extract_price_points(html_doc)
        self.assertEqual(prices, ["$19/mo", "$199/mo"])
        bare_only = "<div>Starter $20 · Scale $100 · Snippet $6 $7 $0.60</div>"
        self.assertEqual(detector.extract_price_points(bare_only), ["$100", "$20"])
        prev = {"tech_stack": [], "payment_gateways": [], "price_points": ["$0.13", "$6", "$7", "$8", "$19", "$19/mo", "$199/mo", "$20"]}
        curr = {"domain": "apify.com", "category": "data_infra", "tech_stack": [], "payment_gateways": [], "price_points": ["$19/mo", "$199/mo"]}
        self.assertIsNone(detector.compute_site_diff(prev, curr, "2026-12-31"))

    def test_same_day_rerun_replaces_prior_diffs_for_date(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            seeds_f = tmp_dir / "seeds.json"
            seeds_f.write_text(json.dumps({"domains": [{"domain": "demo.ai", "category": "ai_app"}]}), encoding="utf-8")
            data_dir = tmp_dir / "data"
            data_dir.mkdir(parents=True, exist_ok=True)
            snaps_f = data_dir / "stackpulse_snapshots.json"
            diffs_f = data_dir / "stackpulse_diffs.json"
            latest_f = data_dir / "stackpulse_latest.json"
            today = collector.shanghai_date_str()
            snaps_f.write_text(json.dumps({"demo.ai": {"last_seen": "2026-12-30", "tech_stack": ["Cloudflare"], "payment_gateways": [], "price_points": ["$19/mo"]}}), encoding="utf-8")
            diffs_f.write_text(json.dumps([
                {"date": today, "domain": "stale-noise.ai", "prices_added": ["$1"]},
                {"date": "2026-12-30", "domain": "older.ai", "prices_added": ["$29/mo"]},
            ]), encoding="utf-8")
            fake_rec = {
                "domain": "demo.ai", "category": "ai_app", "reachable": True, "robots_blocked": False,
                "http_status": 200, "pricing_checked": True, "tech_stack": ["Cloudflare"],
                "payment_gateways": [], "ai_signals": {}, "price_points": ["$29/mo"],
            }
            with mock.patch.object(collector, "DATA_DIR", data_dir), \
                 mock.patch.object(collector, "SEEDS_FILE", seeds_f), \
                 mock.patch.object(collector, "LATEST_FILE", latest_f), \
                 mock.patch.object(collector, "SNAPSHOTS_FILE", snaps_f), \
                 mock.patch.object(collector, "DIFFS_FILE", diffs_f), \
                 mock.patch.object(collector, "probe_domain", return_value=fake_rec):
                summary = collector.run_collector(max_workers=1)
            saved = json.loads(diffs_f.read_text(encoding="utf-8"))
            self.assertEqual(summary["diffs_today"], 1)
            self.assertEqual(len(saved), 2)
            self.assertEqual([r["domain"] for r in saved], ["demo.ai", "older.ai"])

    def test_pricing_unchecked_never_emits_removal_or_wipes_snapshot(self) -> None:
        import tempfile
        prev = {"tech_stack": ["Cloudflare"], "payment_gateways": [], "price_points": ["$8/mo", "$30/mo", "$100/mo"]}
        curr = {
            "domain": "cursor.com", "category": "ai_dev", "pricing_checked": False,
            "tech_stack": ["Cloudflare"], "payment_gateways": [], "price_points": [],
        }
        self.assertIsNone(detector.compute_site_diff(prev, curr, "2027-01-01"))

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            seeds_f = tmp_dir / "seeds.json"
            seeds_f.write_text(json.dumps({"domains": [{"domain": "cursor.com", "category": "ai_dev"}]}), encoding="utf-8")
            data_dir = tmp_dir / "data"
            data_dir.mkdir(parents=True, exist_ok=True)
            snaps_f = data_dir / "stackpulse_snapshots.json"
            diffs_f = data_dir / "stackpulse_diffs.json"
            latest_f = data_dir / "stackpulse_latest.json"
            snaps_f.write_text(json.dumps({"cursor.com": {"last_seen": "2026-12-31", **prev}}), encoding="utf-8")
            fake_rec = {
                "domain": "cursor.com", "category": "ai_dev", "reachable": True, "robots_blocked": False,
                "http_status": 200, "pricing_checked": False, "tech_stack": ["Cloudflare"],
                "payment_gateways": [], "ai_signals": {}, "price_points": [],
            }
            with mock.patch.object(collector, "DATA_DIR", data_dir), \
                 mock.patch.object(collector, "SEEDS_FILE", seeds_f), \
                 mock.patch.object(collector, "LATEST_FILE", latest_f), \
                 mock.patch.object(collector, "SNAPSHOTS_FILE", snaps_f), \
                 mock.patch.object(collector, "DIFFS_FILE", diffs_f), \
                 mock.patch.object(collector, "probe_domain", return_value=fake_rec):
                summary = collector.run_collector(max_workers=1)
            saved_snaps = json.loads(snaps_f.read_text(encoding="utf-8"))
            self.assertEqual(summary["diffs_today"], 0)
            self.assertEqual(saved_snaps["cursor.com"]["price_points"], ["$8/mo", "$30/mo", "$100/mo"])

    def test_large_unit_tier_list_does_not_truncate_at_16_or_oscillate(self) -> None:
        tiers = [
            "$1/mo", "$10/mo", "$19/mo", "$20/mo", "$25/mo", "$30/mo", "$100/mo", "$135/mo",
            "$160/mo", "$175/mo", "$200/mo", "$225/mo", "$1000/mo", "$1500/mo", "$1700/mo",
            "$2500/mo", "$11000/mo",
        ]
        filtered_full = detector._filter_main_tier_prices(tiers)
        self.assertEqual(len(filtered_full), 17)
        self.assertIn("$30/mo", filtered_full)
        self.assertIn("$1/mo", filtered_full)

        # Removing $1/mo must NOT cause $30/mo to appear/disappear as a spurious diff
        prev = {"tech_stack": [], "payment_gateways": [], "price_points": tiers[1:]}
        curr = {"domain": "render.com", "category": "dev_infra", "tech_stack": [], "payment_gateways": [], "price_points": tiers}
        diff = detector.compute_site_diff(prev, curr, "2027-01-03")
        self.assertIsNotNone(diff)
        self.assertEqual(diff["prices_added"], ["$1/mo"])
        self.assertEqual(diff["prices_removed"], [])

    def test_corrupted_digitless_price_baseline_does_not_emit_false_additions(self) -> None:
        prev = {
            "tech_stack": ["Cloudflare"],
            "payment_gateways": [],
            "price_points": ["/mo", "/mo", "/mo", "/mo"],
        }
        curr = {
            "domain": "cursor.com",
            "category": "ai_dev",
            "pricing_checked": True,
            "tech_stack": ["Cloudflare"],
            "payment_gateways": [],
            "price_points": ["$8/mo", "$30/mo", "$100/mo", "$200/mo"],
        }
        self.assertIsNone(detector.compute_site_diff(prev, curr, "2027-01-03"))


if __name__ == "__main__":
    unittest.main()
