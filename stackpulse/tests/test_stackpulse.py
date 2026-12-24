"""Offline unit tests for 09-StackPulse (#27) detector, robots.txt politeness, diffs, and offline MCP."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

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


if __name__ == "__main__":
    unittest.main()
