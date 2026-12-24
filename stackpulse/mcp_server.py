"""StackPulse MCP Server (100% Offline Pre-Generated Static Telemetry / Zero-SSRF)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).resolve().parent / "data"
DISCLAIMER = "Objective static StackPulse telemetry (Layer-1 sandbox). Not commercial, investment, or legal advice."

TOOLS = [
    {
        "name": "stackpulse_lookup_site",
        "description": "Lookup offline pre-generated tech stack, payment gateway & pricing telemetry for AI/SaaS domains (0 outbound calls).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "domain": {"type": "string", "description": "Domain substring (e.g. stripe.com, cursor.com)"},
                "tech": {"type": "string", "description": "Optional technology/payment filter (e.g. Cloudflare, Paddle, Stripe)"},
                "limit": {"type": "integer", "default": 20},
            },
        },
    },
    {
        "name": "stackpulse_recent_diffs",
        "description": "Return historical tech-stack, payment-gateway, and public pricing-point diffs from offline ledger.",
        "inputSchema": {
            "type": "object",
            "properties": {"limit": {"type": "integer", "default": 20}},
        },
    },
]


def _load(name: str, default: Any) -> Any:
    p = DATA_DIR / name
    if not p.exists():
        return default
    try:
        return json.loads(p.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return default


def handle_rpc(req: dict[str, Any]) -> dict[str, Any] | None:
    req_id = req.get("id")
    method = str(req.get("method") or "")
    params = req.get("params") if isinstance(req.get("params"), dict) else {}

    if method == "notifications/initialized":
        return None
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2025-03-26",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "stackpulse-static-telemetry", "version": "0.1.0"},
            },
        }
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        tname = str(params.get("name") or "")
        targs = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
        limit = max(1, min(int(targs.get("limit") or 20), 50))
        if tname == "stackpulse_lookup_site":
            latest = _load("stackpulse_latest.json", {})
            sites = latest.get("sites") if isinstance(latest, dict) else []
            dq = str(targs.get("domain") or "").strip().lower()
            tq = str(targs.get("tech") or "").strip().lower()
            hits = [
                s for s in (sites or [])
                if (not dq or dq in str(s.get("domain", "")).lower())
                and (not tq or any(tq in x.lower() for x in (s.get("tech_stack") or [])))
            ]
            out = {"generated_at": latest.get("generated_at") if isinstance(latest, dict) else None, "count": len(hits), "sites": hits[:limit], "disclaimer": DISCLAIMER}
        elif tname == "stackpulse_recent_diffs":
            diffs = _load("stackpulse_diffs.json", [])
            out = {"count": len(diffs), "diffs": diffs[:limit], "disclaimer": DISCLAIMER}
        else:
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Unknown tool: {tname}"}}
        return {"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False, indent=2)}]}}
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}


def main() -> int:
    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except Exception:
            continue
        resp = handle_rpc(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
