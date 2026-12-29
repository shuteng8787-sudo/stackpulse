# StackPulse (09 · #27 · Layer-1 Sandbox)

[![Live Portal](https://img.shields.io/badge/Live%20Portal-StackPulse-0ea5e9)](https://shuteng8787-sudo.github.io/stackpulse/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

> **Global Top AI & SaaS Tech-Stack, Payment Gateway & Pricing-Change Primitive**  
> Zero LLM tokens · Zero cash spend · Pure Python 3.14 stdlib · Strict `robots.txt` Politeness · Minimal Structured Diff Storage (`< 200 MB` hard cap)

- **Live Portal & Diff Explorer**: <https://shuteng8787-sudo.github.io/stackpulse/>

## What It Answers

- *Which payment gateways (`Stripe`, `Paddle`, `Lemon Squeezy`, `Adyen`, etc.) and frameworks power leading AI & SaaS products?*
- *Which monitored domains expose `/llms.txt` or `MCP` documentation links alongside their pricing pages?*
- *What structured tech-stack or pricing tier changes occurred across snapshots without building a heavy scraper?*

## 30-Second Quickstart (Zero `npm` / `PyPI` Install Required)

```bash
git clone --depth 1 https://github.com/shuteng8787-sudo/stackpulse.git && cd stackpulse
python stackpulse/cli.py --tech Stripe --limit 3
python stackpulse/cli.py --diffs
```

## What It Does
1. **Polite Static Fingerprinting** (`stackpulse/collector.py` & `detector.py`): Respects `robots.txt`, performs lightweight HTTP GET checks across curated top AI & SaaS domains (hard capped `<= 1,000` domains; zero headless browser, zero IP-abuse risk), extracting:
   - Hosting & frameworks (`Cloudflare`, `Vercel`, `Next.js`, `Netlify`, `Webflow`, `Framer`, `Shopify`, `Astro`, `Nuxt`, `WordPress`)
   - Public payment/billing footprints (`Stripe`, `Paddle`, `Dodo Payments`, `Waffo`, `Lemon Squeezy`, `Chargebee`, `Braintree`, `PayPal`, `Adyen`)
   - Analytics & support (`PostHog`, `Plausible`, `Google Analytics`, `Segment`, `Intercom`, `Crisp`, `Zendesk`)
   - AI readiness signals (`llms.txt` link, `MCP` docs reference, OpenAPI/SDK links)
   - Public pricing tier price-point tokens (`$XX/mo`, `$XXX/yr`, `Free`, `Enterprise`)
2. **Time-Compounding Diff Ledger**: Appends only minimal structured field-level changes (`tech_added`, `tech_removed`, `payment_changed`, `prices_added`, `prices_removed`) to `data/stackpulse_diffs.json`.
3. **100% Offline Static Read-Only CLI & MCP Primitive** (Zero outbound network / SSRF-proof):
   ```bash
   python stackpulse/cli.py --tech Stripe
   python stackpulse/cli.py --diffs
   python stackpulse/mcp_server.py
   ```

## Disclaimer
Independent Layer-1 open-data sandbox. Objective technical telemetry extracted strictly from publicly accessible HTTP headers and HTML documents while respecting `robots.txt`. Not commercial intelligence advice, endorsement, investment advice, or legal advice. MIT License.
