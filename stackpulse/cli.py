"""StackPulse Offline Static Read-Only CLI (0 outbound network calls / SSRF-proof)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DATA_DIR = Path(__file__).resolve().parent / "data"
DISCLAIMER = "Objective static StackPulse telemetry only. Not commercial, investment, or legal advice."


def _load(name: str, default):
    p = DATA_DIR / name
    if not p.exists():
        return default
    return json.loads(p.read_text(encoding="utf-8", errors="replace"))


def main() -> int:
    ap = argparse.ArgumentParser(description="StackPulse offline static tech-stack & pricing-diff lookup")
    ap.add_argument("--domain", default="", help="Filter by domain substring")
    ap.add_argument("--tech", default="", help="Filter by technology or payment gateway (e.g. Stripe, Cloudflare)")
    ap.add_argument("--diffs", action="store_true", help="Show recent tech-stack & pricing diffs")
    ap.add_argument("--limit", type=int, default=30)
    args = ap.parse_args()

    if args.diffs:
        diffs = _load("stackpulse_diffs.json", [])
        print(json.dumps({"count": len(diffs), "diffs": diffs[: args.limit], "disclaimer": DISCLAIMER}, ensure_ascii=False, indent=2))
        return 0

    latest = _load("stackpulse_latest.json", {})
    sites = latest.get("sites") or []
    d_q = args.domain.strip().lower()
    t_q = args.tech.strip().lower()
    out = [
        s for s in sites
        if (not d_q or d_q in str(s.get("domain", "")).lower())
        and (not t_q or any(t_q in x.lower() for x in (s.get("tech_stack") or [])))
    ]
    print(json.dumps({"generated_at": latest.get("generated_at"), "count": len(out), "sites": out[: args.limit], "disclaimer": DISCLAIMER}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
