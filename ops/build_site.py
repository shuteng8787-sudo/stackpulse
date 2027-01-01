"""Build StackPulse (09 · #27 · Layer-1 Sandbox) single-page client-side search index & 7/7 SEO/GEO.

Zero static-file explosion: serves 1 interactive SPA reading compact JSON indexes (< 500 KB).
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

OPS_DIR = Path(__file__).resolve().parent
ROOT_DIR = OPS_DIR.parent
DIST_DIR = ROOT_DIR / "dist-site"
BASE_URL = "https://shuteng8787-sudo.github.io/stackpulse"


def _load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8", errors="replace"))


def build_all() -> dict[str, Any]:
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    (DIST_DIR / ".nojekyll").write_text("", encoding="utf-8")
    data_out = DIST_DIR / "data"
    data_out.mkdir(parents=True, exist_ok=True)

    latest = _load_json(ROOT_DIR / "stackpulse" / "data" / "stackpulse_latest.json", {})
    diffs = _load_json(ROOT_DIR / "stackpulse" / "data" / "stackpulse_diffs.json", [])
    (data_out / "stackpulse_latest.json").write_text(json.dumps(latest, ensure_ascii=False, indent=2), encoding="utf-8")
    (data_out / "stackpulse_diffs.json").write_text(json.dumps(diffs, ensure_ascii=False, indent=2), encoding="utf-8")

    s = latest.get("summary") if isinstance(latest, dict) else {}
    built_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    built_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    json_ld = json.dumps(
        [
            {
                "@context": "https://schema.org",
                "@type": "Organization",
                "name": "StackPulse",
                "url": f"{BASE_URL}/",
                "description": "Polite robots.txt-compliant AI & SaaS tech-stack, payment gateway, and public pricing diff telemetry.",
            },
            {
                "@context": "https://schema.org",
                "@type": "Dataset",
                "name": "StackPulse AI & SaaS Tech Stack, Payment Gateway & Pricing Diff Index",
                "description": "Daily robots.txt-compliant tech stack, payment gateway (Stripe/Paddle/Dodo/Shopify), and public pricing diff telemetry. Objective technical telemetry only; not commercial, investment, or legal advice.",
                "url": f"{BASE_URL}/",
                "license": "https://opensource.org/licenses/MIT",
                "dateModified": built_iso,
                "creator": {"@type": "Organization", "name": "StackPulse"},
                "distribution": [
                    {"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": f"{BASE_URL}/api/v1/latest.json"},
                    {"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": f"{BASE_URL}/data/stackpulse_latest.json"},
                    {"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": f"{BASE_URL}/data/stackpulse_diffs.json"},
                ],
            },
        ],
        ensure_ascii=False,
    )

    index_html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>StackPulse — AI &amp; SaaS Tech Stack, Payment Gateway &amp; Pricing Diff Index</title>
<meta name="description" content="Polite robots.txt-compliant daily tech stack, payment gateway (Stripe/Paddle/Dodo/Shopify), llms.txt/MCP readiness, and public pricing diff primitive for top AI &amp; SaaS sites." />
<meta property="og:title" content="StackPulse — AI &amp; SaaS Tech Stack &amp; Pricing Diff Primitive" />
<meta property="og:description" content="Time-compounding open telemetry ledger of AI &amp; SaaS hosting, payment gateways, and public pricing changes." />
<meta property="og:type" content="website" />
<meta property="og:url" content="{BASE_URL}/" />
<script type="application/ld+json">{json_ld}</script>
<style>
  :root{{--bg:#0b101b;--card:#141c2f;--border:#273552;--text:#e6edf7;--muted:#8fa3bf;--accent:#34d399;--blue:#38bdf8;}}
  *{{box-sizing:border-box}} body{{margin:0;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--text);line-height:1.5}}
  .wrap{{max-width:1160px;margin:0 auto;padding:28px 18px 60px}}
  .hero{{background:linear-gradient(135deg,#064e3b,#0b101b);border:1px solid var(--border);border-radius:14px;padding:22px;margin-bottom:20px}}
  h1{{margin:0 0 8px;font-size:1.75rem}} .muted{{color:var(--muted);font-size:0.88rem}}
  .kpi-row{{display:grid;grid-template-columns:repeat(auto-fit,minmax(155px,1fr));gap:12px;margin-top:14px}}
  .kpi{{background:#0b101baa;border:1px solid var(--border);border-radius:10px;padding:12px}}
  .kpi strong{{display:block;font-size:1.45rem;color:#fff}}
  .card{{background:var(--card);border:1px solid var(--border);border-radius:12px;padding:18px;margin-bottom:18px}}
  .controls{{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:14px}}
  input,select{{background:#080d17;color:var(--text);border:1px solid var(--border);border-radius:8px;padding:8px 10px;font-size:0.88rem}}
  .tag{{display:inline-block;padding:2px 7px;border-radius:999px;font-size:0.75rem;background:#0f293a;color:#bae6fd;margin:2px 4px 2px 0}}
  .tag.pay{{background:#064e3b;color:#a7f3d0}}
  table{{width:100%;border-collapse:collapse;font-size:0.84rem}} th,td{{padding:8px;border-bottom:1px solid var(--border);text-align:left;vertical-align:top}}
  th{{color:#cbd5e1}} code{{color:#bae6fd}} footer{{margin-top:28px;color:var(--muted);font-size:0.82rem;text-align:center}}
</style>
</head>
<body>
<div class="wrap">
  <section class="hero">
    <h1>StackPulse (#27) — AI &amp; SaaS Tech Stack &amp; Pricing Diff Primitive</h1>
    <p class="muted">Single-page client-side query index across curated top AI &amp; SaaS domains (hard cap &le;1,000 sites, strict <code>robots.txt</code> politeness, minimal diff archive). JSON: <a href="data/stackpulse_latest.json" style="color:var(--accent)">stackpulse_latest.json</a> · <a href="data/stackpulse_diffs.json" style="color:var(--accent)">stackpulse_diffs.json</a></p>
    <div class="kpi-row">
      <div class="kpi"><strong>{s.get('scanned', 0)}</strong><span class="muted">Domains Monitored</span></div>
      <div class="kpi"><strong>{s.get('probed_ok', 0)}</strong><span class="muted">Reachable Snapshots</span></div>
      <div class="kpi"><strong>{s.get('with_payment_signal', 0)}</strong><span class="muted">Payment Signals</span></div>
      <div class="kpi"><strong>{s.get('with_pricing_points', 0)}</strong><span class="muted">Public Price Points</span></div>
      <div class="kpi"><strong>{s.get('diffs_total', 0)}</strong><span class="muted">Archived Diffs</span></div>
    </div>
  </section>

  <section class="card">
    <h2>Interactive Tech-Stack &amp; Payment Explorer</h2>
    <div class="controls">
      <input id="qDom" type="search" placeholder="Filter domain (e.g. cursor, supabase)..." oninput="render()" style="min-width:240px"/>
      <input id="qTech" type="search" placeholder="Filter tech/payment (e.g. Cloudflare, Stripe)..." oninput="render()" style="min-width:250px"/>
      <select id="qCat" onchange="render()"><option value="">All Categories</option></select>
      <button onclick="downloadSnapshotPNG()" style="background:#059669;color:#fff;border:none;border-radius:8px;padding:8px 12px;cursor:pointer;font-weight:600;font-size:0.84rem">Download Snapshot PNG</button>
      <button onclick="downloadSnapshotSVG()" style="background:transparent;color:#e6edf7;border:1px solid #273552;border-radius:8px;padding:8px 12px;cursor:pointer;font-size:0.84rem">Download SVG</button>
    </div>
    <div id="snapCardBox" style="margin-bottom:14px"></div>
    <div style="overflow-x:auto">
      <table><thead><tr><th>Domain</th><th>Category</th><th>Hosting &amp; Stack</th><th>Payment Signals</th><th>Public Price Points</th></tr></thead>
      <tbody id="rows"></tbody></table>
    </div>
  </section>

  <section class="card">
    <h2>Recent Tech-Stack &amp; Pricing Diffs</h2>
    <div id="diffsBox" class="muted"></div>
  </section>

  <section class="card">
    <h2>Offline Read-Only CLI &amp; MCP Primitive (Zero-SSRF)</h2>
    <pre style="background:#080d17;padding:12px;border-radius:8px;overflow-x:auto;font-size:0.84rem"><code>python stackpulse/cli.py --tech Stripe
python stackpulse/cli.py --diffs
python stackpulse/mcp_server.py   # Offline pre-generated JSON-RPC 2.0 MCP tools</code></pre>
  </section>

  <footer>StackPulse — Independent Layer-1 Open-Data Sandbox · Built {built_at} · Objective technical telemetry from public HTTP headers and HTML documents while respecting robots.txt. Not commercial intelligence, investment, or legal advice. MIT License.</footer>
</div>
<script>
const LATEST = {json.dumps(latest, ensure_ascii=False)};
const DIFFS = {json.dumps(diffs[:50], ensure_ascii=False)};
const SITES = LATEST.sites || [];
(function initCats(){{
  const sel = document.getElementById('qCat');
  Array.from(new Set(SITES.map(s=>s.category).filter(Boolean))).sort().forEach(c=>{{
    const opt=document.createElement('option'); opt.value=c; opt.textContent=c; sel.appendChild(opt);
  }});
}})();
function render(){{
  const dq=(document.getElementById('qDom').value||'').toLowerCase().trim();
  const tq=(document.getElementById('qTech').value||'').toLowerCase().trim();
  const cat=document.getElementById('qCat').value;
  const list=SITES.filter(s=>{{
    if(dq && !(s.domain||'').toLowerCase().includes(dq)) return false;
    if(cat && s.category!==cat) return false;
    if(tq && !(s.tech_stack||[]).some(t=>t.toLowerCase().includes(tq))) return false;
    return true;
  }});
  document.getElementById('rows').innerHTML = list.map(s=>{{
    const stack=(s.tech_stack||[]).filter(t=>!(s.payment_gateways||[]).includes(t)).map(t=>`<span class="tag">${{t}}</span>`).join('') || '<span class="muted">-</span>';
    const pays=(s.payment_gateways||[]).map(t=>`<span class="tag pay">${{t}}</span>`).join('') || '<span class="muted">-</span>';
    const px=(s.price_points||[]).slice(0,6).join(', ') || '<span class="muted">-</span>';
    const st=s.robots_blocked?'robots_blocked':(s.reachable?'':'unreachable');
    return `<tr><td><strong>${{s.domain}}</strong> ${{st?`<span class="muted">(${{st}})</span>`:''}}</td><td><code>${{s.category||''}}</code></td><td>${{stack}}</td><td>${{pays}}</td><td>${{px}}</td></tr>`;
  }}).join('') || '<tr><td colspan="5" class="muted">No matching domains.</td></tr>';
  renderSnapCard(list);
}}
function escXml(v){{ return String(v||'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }}
function renderSnapCard(list){{
  const top = list[0];
  const ts = escXml(LATEST.generated_at || '');
  const title = top ? `${{escXml(top.domain)}} (${{escXml(top.category)}})` : `${{list.length}} Matched Sites`;
  const stackTxt = top ? escXml((top.tech_stack||[]).slice(0,6).join(' · ') || 'No public signature') : `Showing ${{list.length}} domains`;
  const payTxt = top ? escXml((top.payment_gateways||[]).join(', ') || 'None detected in static HTML') : '-';
  const pxTxt = top ? escXml((top.price_points||[]).slice(0,6).join(', ') || 'No static price points') : '-';
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 215" width="640" height="215" style="max-width:640px;width:100%;height:auto;border-radius:12px;border:1px solid #273552">
    <defs><linearGradient id="spBg" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#064e3b"/><stop offset="100%" stop-color="#0b101b"/></linearGradient></defs>
    <rect width="640" height="215" rx="12" fill="url(#spBg)"/>
    <text x="24" y="34" fill="#34d399" font-size="13" font-weight="700" font-family="system-ui,sans-serif">STACKPULSE · PUBLIC TECH &amp; PRICING SNAPSHOT</text>
    <text x="24" y="64" fill="#ffffff" font-size="22" font-weight="700" font-family="system-ui,sans-serif">${{title}}</text>
    <text x="24" y="94" fill="#bae6fd" font-size="13" font-family="system-ui,sans-serif">Stack: ${{stackTxt}}</text>
    <text x="24" y="118" fill="#a7f3d0" font-size="13" font-family="system-ui,sans-serif">Payment Footprint: ${{payTxt}}</text>
    <text x="24" y="142" fill="#e6edf7" font-size="13" font-family="system-ui,sans-serif">Public Price Tokens: ${{pxTxt}}</text>
    <text x="24" y="176" fill="#8fa3bf" font-size="11" font-family="system-ui,sans-serif">Snapshot: ${{ts}} · Objective public HTTP/HTML telemetry only (robots.txt respected); not commercial/investment advice.</text>
    <text x="24" y="196" fill="#64748b" font-size="11" font-family="system-ui,sans-serif">100% browser-local render · shuteng8787-sudo.github.io/stackpulse</text>
  </svg>`;
  window._lastStackCardSvg = svg;
  const box = document.getElementById('snapCardBox');
  if (box) box.innerHTML = svg;
}}
function downloadSnapshotSVG(){{
  if(!window._lastStackCardSvg) return;
  const a=document.createElement('a'); a.href=URL.createObjectURL(new Blob([window._lastStackCardSvg],{{type:'image/svg+xml;charset=utf-8'}})); a.download='stackpulse-snapshot-card.svg'; a.click();
}}
function downloadSnapshotPNG(){{
  if(!window._lastStackCardSvg) return;
  const img=new Image(), url=URL.createObjectURL(new Blob([window._lastStackCardSvg],{{type:'image/svg+xml;charset=utf-8'}}));
  img.onload=()=>{{ const c=document.createElement('canvas'); c.width=1280; c.height=430; const ctx=c.getContext('2d'); ctx.scale(2,2); ctx.drawImage(img,0,0); URL.revokeObjectURL(url); const a=document.createElement('a'); a.href=c.toDataURL('image/png'); a.download='stackpulse-snapshot-card.png'; a.click(); }};
  img.src=url;
}}
document.getElementById('diffsBox').innerHTML = DIFFS.length
  ? '<ul>' + DIFFS.map(d=>`<li><code>${{d.date}}</code> <strong>${{d.domain}}</strong>: +tech [${{(d.tech_added||[]).join(',')}}] +price [${{(d.prices_added||[]).join(',')}}] -price [${{(d.prices_removed||[]).join(',')}}]</li>`).join('') + '</ul>'
  : 'Baseline snapshot recorded today — diffs populate automatically on subsequent daily runs when public stacks or prices change.';
render();
</script>
</body>
</html>
"""
    (DIST_DIR / "index.html").write_text(index_html, encoding="utf-8")
    api_dir = DIST_DIR / "api" / "v1"
    api_dir.mkdir(parents=True, exist_ok=True)
    (api_dir / "latest.json").write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "project": "StackPulse",
                "generated_at": built_iso,
                "license": "MIT",
                "disclaimer": "Objective technical telemetry from public HTTP headers and HTML documents while respecting robots.txt. Not commercial intelligence, investment, or legal advice.",
                "summary": s,
                "endpoints": {
                    "latest": f"{BASE_URL}/data/stackpulse_latest.json",
                    "diffs": f"{BASE_URL}/data/stackpulse_diffs.json",
                },
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    (DIST_DIR / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {BASE_URL}/sitemap.xml\n", encoding="utf-8")
    (DIST_DIR / "llms.txt").write_text(
        f"# StackPulse (09 · #27 · Layer-1 Sandbox)\n"
        f"> Polite robots.txt-compliant AI & SaaS tech-stack, payment gateway, and public pricing diff primitive.\n\n"
        f"- Explorer SPA: {BASE_URL}/\n"
        f"- Static API v1 Snapshot: {BASE_URL}/api/v1/latest.json\n"
        f"- Latest Telemetry JSON: {BASE_URL}/data/stackpulse_latest.json\n"
        f"- Historical Diffs JSON: {BASE_URL}/data/stackpulse_diffs.json\n",
        encoding="utf-8",
    )
    (DIST_DIR / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"  <url><loc>{BASE_URL}/</loc><lastmod>{today}</lastmod></url>\n</urlset>\n",
        encoding="utf-8",
    )
    pub_date = datetime.now(timezone.utc).strftime("%a, %d %b %Y %H:%M:%S +0000")
    (DIST_DIR / "feed.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel>'
        f"<title>StackPulse Tech &amp; Pricing Diff Feed</title><link>{BASE_URL}/</link>"
        "<description>Daily AI &amp; SaaS tech-stack, payment gateway, and pricing diff telemetry.</description>"
        f"<lastBuildDate>{pub_date}</lastBuildDate><item>"
        f"<title>Snapshot {today}: {s.get('probed_ok', 0)}/{s.get('scanned', 0)} sites probed, {s.get('diffs_today', 0)} diffs today</title>"
        f"<link>{BASE_URL}/</link><guid>{BASE_URL}/#{today}</guid><pubDate>{pub_date}</pubDate>"
        f"<description>Payment signals: {s.get('with_payment_signal', 0)}, Price points: {s.get('with_pricing_points', 0)}</description>"
        "</item></channel></rss>\n",
        encoding="utf-8",
    )
    return {"ok": True, "built_at": built_at, "dist_dir": str(DIST_DIR)}


if __name__ == "__main__":
    print(json.dumps(build_all(), ensure_ascii=False, indent=2))
