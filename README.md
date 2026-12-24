# StackPulse (09 · #27 · Layer-1 Sandbox)

> **Global Top AI & SaaS Tech-Stack, Payment Gateway & Pricing-Change Primitive**  
> Zero LLM tokens · Zero cash spend · Pure Python 3.14 stdlib · Strict `robots.txt` Politeness · Minimal Structured Diff Storage (`< 200 MB` hard cap)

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
