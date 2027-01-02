"""Deterministic static tech-stack, payment-gateway, AI-readiness & pricing-diff detector."""

from __future__ import annotations

import html
import re
from typing import Any

TECH_SIGNATURES: list[tuple[str, str, re.Pattern[str]]] = [
    # Hosting & Web Frameworks
    ("Cloudflare", "hosting", re.compile(r"cloudflare|cf-ray|__cf_bm", re.I)),
    ("Vercel", "hosting", re.compile(r"x-vercel-id|vercel\.com|_vercel/insights", re.I)),
    ("Netlify", "hosting", re.compile(r"x-nf-request-id|netlify", re.I)),
    ("Next.js", "framework", re.compile(r"/_next/static|__NEXT_DATA__|x-powered-by:\s*next\.js", re.I)),
    ("Nuxt", "framework", re.compile(r"/_nuxt/|__NUXT__", re.I)),
    ("Astro", "framework", re.compile(r"astro-island|generator\"?\s+content=\"?astro", re.I)),
    ("Webflow", "framework", re.compile(r"website-files\.com|data-wf-site|webflow", re.I)),
    ("Framer", "framework", re.compile(r"framerusercontent\.com|framer\.com/m/", re.I)),
    ("Shopify", "framework", re.compile(r"cdn\.shopify\.com|myshopify\.com", re.I)),
    ("WordPress", "framework", re.compile(r"/wp-content/|/wp-includes/", re.I)),
    # Payment & Billing Gateways
    ("Stripe", "payment", re.compile(r"js\.stripe\.com|checkout\.stripe\.com|stripe\.com/v3", re.I)),
    ("Paddle", "payment", re.compile(r"cdn\.paddle\.com|paddle\.js|paddle\.com", re.I)),
    ("Dodo Payments", "payment", re.compile(r"dodopayments\.com|checkout\.dodopayments", re.I)),
    ("Waffo", "payment", re.compile(r"waffo\.com|pancake\.waffo", re.I)),
    ("Lemon Squeezy", "payment", re.compile(r"lemonsqueezy\.com|assets\.lemonsqueezy", re.I)),
    ("Chargebee", "payment", re.compile(r"js\.chargebee\.com|chargebee\.com", re.I)),
    ("Braintree", "payment", re.compile(r"braintreegateway\.com|braintree-api", re.I)),
    ("PayPal", "payment", re.compile(r"paypal\.com/sdk/js|paypalobjects\.com", re.I)),
    ("Adyen", "payment", re.compile(r"checkoutshopper-live\.adyen\.com|adyen\.com", re.I)),
    # Analytics & Support
    ("PostHog", "analytics", re.compile(r"posthog\.com|app\.posthog|us\.i\.posthog", re.I)),
    ("Plausible", "analytics", re.compile(r"plausible\.io/js/", re.I)),
    ("Google Analytics", "analytics", re.compile(r"googletagmanager\.com|gtag\(|google-analytics\.com", re.I)),
    ("Segment", "analytics", re.compile(r"cdn\.segment\.com/analytics\.js", re.I)),
    ("Intercom", "support", re.compile(r"widget\.intercom\.io|intercomcdn\.com", re.I)),
    ("Crisp", "support", re.compile(r"client\.crisp\.chat", re.I)),
    ("Zendesk", "support", re.compile(r"static\.zdassets\.com|zendesk\.com", re.I)),
]

PRICE_TOKEN_RE = re.compile(
    r"(?P<sym>\$|€|£)\s*(?P<amt>\d{1,4}(?:,\d{3})*(?:\.\d{1,2})?)\s*(?P<unit>/\s*(?:mo(?:nth)?|yr|year|seat|user)|per\s+(?:month|year|seat|user))?",
    re.I,
)


def is_robots_allowed(robots_txt: str, path: str, agent_name: str = "stackpulse") -> bool:
    """Conservative robots.txt Disallow check for our crawler & wildcard `*`."""
    if not robots_txt:
        return True
    target = path if path.startswith("/") else f"/{path}"
    groups: dict[str, list[tuple[str, str]]] = {}
    cur_agents: list[str] = []
    saw_rule = False
    for raw in robots_txt.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        k, v = line.split(":", 1)
        kl, val = k.strip().lower(), v.strip()
        if kl == "user-agent":
            if saw_rule:
                cur_agents = []
                saw_rule = False
            ag = val.lower()
            cur_agents.append(ag)
            groups.setdefault(ag, [])
        elif kl in ("allow", "disallow") and cur_agents:
            saw_rule = True
            for ag in cur_agents:
                groups[ag].append((kl, val))

    rules = groups.get(agent_name.lower()) or groups.get("*") or []
    best_len = -1
    best_allow = True
    for kind, prefix in rules:
        if not prefix:
            continue
        clean = prefix.rstrip("*")
        if target.startswith(clean) and len(clean) > best_len:
            best_len = len(clean)
            best_allow = (kind == "allow")
    return best_allow


def _parse_price_token(tok: str) -> tuple[str, float, str] | None:
    m = re.match(r"^(?P<sym>\$|€|£)(?P<amt>\d+(?:\.\d{1,2})?)(?P<unit>/mo|/yr|/seat)?$", tok.strip())
    if not m:
        return None
    return m.group("sym"), float(m.group("amt")), m.group("unit") or ""


def _filter_main_tier_prices(tokens: set[str] | list[str]) -> list[str]:
    """Keep explicit unit-bearing tier prices first and filter bare dynamic micro-fragments."""
    max_tier_prices = 64
    unit_entries: dict[str, tuple[float, str, str]] = {}
    unit_keys: set[tuple[str, float]] = set()
    bare_candidates: list[tuple[str, float, str]] = []

    for tok in tokens:
        parsed = _parse_price_token(tok)
        if not parsed:
            continue
        sym, val, unit = parsed
        if unit:
            unit_entries[tok] = (val, unit, sym)
            unit_keys.add((sym, val))
        else:
            bare_candidates.append((sym, val, tok))

    # When a site already exposes >= 2 explicit unit-bearing tiers (/mo, /yr, /seat),
    # ignore bare unitless numbers so non-tier calculator/example snippets never cause diff noise.
    if len(unit_entries) >= 2:
        ranked_unit = sorted(unit_entries.keys(), key=lambda t: (*unit_entries[t], t))
        return sorted(ranked_unit[:max_tier_prices])

    clean_bare: set[str] = set()
    for sym, val, tok in bare_candidates:
        # Drop unitless micro/fractional usage fragments (< $15 or fractional) and bare duplicates of unit prices
        if val < 15 or val != int(val):
            continue
        if (sym, val) in unit_keys:
            continue
        clean_bare.add(tok)

    prioritized = sorted(unit_entries.keys()) + sorted(clean_bare)
    return sorted(prioritized[:max_tier_prices])


def extract_price_points(html_text: str) -> list[str]:
    """Extract normalized public price points (strictly bounded, 0 LLM tokens)."""
    # Strip script/style blocks so JS constants don't pollute prices
    cleaned = re.sub(r"<(script|style|noscript)[^>]*>.*?</\1>", " ", html_text or "", flags=re.I | re.S)
    plain = html.unescape(re.sub(r"<[^>]+>", " ", cleaned))
    plain = re.sub(r"\s+", " ", plain)
    found: set[str] = set()
    for m in PRICE_TOKEN_RE.finditer(plain):
        amt_str = m.group("amt").replace(",", "")
        try:
            val = float(amt_str)
        except ValueError:
            continue
        if val <= 0 or val > 50000:
            continue
        unit = (m.group("unit") or "").lower().replace(" ", "")
        if not unit and val > 2500:
            continue
        norm_unit = "/mo" if "mo" in unit else ("/yr" if ("yr" in unit or "year" in unit) else ("/seat" if ("seat" in unit or "user" in unit) else ""))
        amt_fmt = str(int(val)) if val == int(val) else f"{val:.2f}"
        found.add(f"{m.group('sym')}{amt_fmt}{norm_unit}")
    return _filter_main_tier_prices(found)


def detect_stack(headers: dict[str, str], home_html: str, pricing_html: str = "") -> dict[str, Any]:
    hdr_blob = "\n".join(f"{k}: {v}" for k, v in (headers or {}).items())
    combined = f"{hdr_blob}\n{home_html[:450_000]}\n{pricing_html[:450_000]}"

    tech_by_cat: dict[str, list[str]] = {"hosting": [], "framework": [], "payment": [], "analytics": [], "support": []}
    for name, cat, pat in TECH_SIGNATURES:
        if pat.search(combined):
            tech_by_cat[cat].append(name)

    ai_signals = {
        "mentions_llms_txt": bool(re.search(r"llms\.txt", combined, re.I)),
        "mentions_mcp": bool(re.search(r"\bmodel\s+context\s+protocol\b|mcp\s+server|/mcp\b", combined, re.I)),
        "mentions_free_tier": bool(re.search(r"\bfree\s+(?:plan|tier|forever|starter)\b|\$0\s*/\s*mo", pricing_html or home_html, re.I)),
        "mentions_enterprise": bool(re.search(r"\benterprise\b", pricing_html or home_html, re.I)),
    }
    prices = extract_price_points(pricing_html) if pricing_html else []
    if not prices and home_html:
        prices = extract_price_points(home_html)
    all_tech = sorted({t for vals in tech_by_cat.values() for t in vals})
    return {
        "tech_stack": all_tech,
        "by_category": tech_by_cat,
        "payment_gateways": sorted(tech_by_cat["payment"]),
        "ai_signals": ai_signals,
        "price_points": prices,
    }


def compute_site_diff(prev: dict[str, Any] | None, curr: dict[str, Any], date_str: str) -> dict[str, Any] | None:
    if not prev:
        return None
    prev_tech = set(prev.get("tech_stack") or [])
    curr_tech = set(curr.get("tech_stack") or [])
    prev_pay = set(prev.get("payment_gateways") or [])
    curr_pay = set(curr.get("payment_gateways") or [])
    prev_raw_px = prev.get("price_points") or []
    curr_raw_px = curr.get("price_points") or []
    prev_px_corrupted = bool(prev_raw_px) and not any(_parse_price_token(t) for t in prev_raw_px)
    curr_px_corrupted = bool(curr_raw_px) and not any(_parse_price_token(t) for t in curr_raw_px)
    prev_px = set(_filter_main_tier_prices(prev_raw_px))
    curr_px = set(_filter_main_tier_prices(curr_raw_px))

    tech_added = sorted(curr_tech - prev_tech)
    tech_removed = sorted(prev_tech - curr_tech)
    pay_added = sorted(curr_pay - prev_pay)
    pay_removed = sorted(prev_pay - curr_pay)
    if curr.get("pricing_checked") is False or prev_px_corrupted or curr_px_corrupted:
        px_added = []
        px_removed = []
    else:
        px_added = sorted(curr_px - prev_px)
        px_removed = sorted(prev_px - curr_px)

    if not any((tech_added, tech_removed, pay_added, pay_removed, px_added, px_removed)):
        return None
    return {
        "date": date_str,
        "domain": curr["domain"],
        "category": curr.get("category", ""),
        "tech_added": tech_added,
        "tech_removed": tech_removed,
        "payment_added": pay_added,
        "payment_removed": pay_removed,
        "prices_added": px_added,
        "prices_removed": px_removed,
    }
