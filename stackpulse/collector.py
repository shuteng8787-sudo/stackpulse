"""StackPulse (#27) Polite Nightly Collector (hard cap <= 1,000 domains, robots.txt respected, minimal diffs)."""

from __future__ import annotations

import json
import os
import socket
import ssl
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parent
DATA_DIR = HERE / "data"
SEEDS_FILE = HERE / "seeds.json"
LATEST_FILE = DATA_DIR / "stackpulse_latest.json"
SNAPSHOTS_FILE = DATA_DIR / "stackpulse_snapshots.json"
DIFFS_FILE = DATA_DIR / "stackpulse_diffs.json"
SHANGHAI_TZ = timezone(timedelta(hours=8))

USER_AGENT = "StackPulse-Telemetry/0.1 (+https://github.com/shuteng8787-sudo/stackpulse)"
MAX_SITES_HARD_CAP = 1000
MAX_DIFFS_ARCHIVE = 500
MAX_HTML_BYTES = 450_000
DISCLAIMER = (
    "Objective technical telemetry from publicly accessible HTTP headers and HTML documents while respecting robots.txt. "
    "Not commercial intelligence advice, endorsement, investment advice, or legal advice."
)

sys.path.insert(0, str(HERE))
import detector  # noqa: E402


def shanghai_date_str(now_dt: datetime | None = None) -> str:
    ref = now_dt or datetime.now(timezone.utc)
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=timezone.utc)
    return ref.astimezone(SHANGHAI_TZ).strftime("%Y-%m-%d")


def _classify_fetch_error(exc: BaseException) -> tuple[str, str]:
    """Classify fetch exceptions into timeout / tls_error / http_status / conn_error."""
    if isinstance(exc, urllib.error.HTTPError):
        return "http_status", f"HTTP {exc.code}"
    if isinstance(exc, (TimeoutError, socket.timeout)):
        return "timeout", f"{type(exc).__name__}: {exc}"[:160]
    if isinstance(exc, ssl.SSLError):
        return "tls_error", f"{type(exc).__name__}: {exc}"[:160]
    if isinstance(exc, urllib.error.URLError):
        inner = exc.reason
        if isinstance(inner, (TimeoutError, socket.timeout)):
            return "timeout", f"URLError: {inner}"[:160]
        if isinstance(inner, ssl.SSLError):
            return "tls_error", f"URLError: {inner}"[:160]
        msg = str(inner).lower()
        if "timed out" in msg or "timeout" in msg:
            return "timeout", f"URLError: {inner}"[:160]
        if any(tok in msg for tok in ("ssl", "tls", "certificate", "handshake", "wrong version")):
            return "tls_error", f"URLError: {inner}"[:160]
        return "conn_error", f"URLError: {inner}"[:160]
    msg = str(exc).lower()
    if "timed out" in msg or "timeout" in msg:
        return "timeout", f"{type(exc).__name__}: {exc}"[:160]
    if any(tok in msg for tok in ("ssl", "tls", "certificate", "handshake")):
        return "tls_error", f"{type(exc).__name__}: {exc}"[:160]
    return "conn_error", f"{type(exc).__name__}: {exc}"[:160]


def _build_openers() -> list[urllib.request.OpenerDirector]:
    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY")
    openers: list[urllib.request.OpenerDirector] = []
    if proxy:
        openers.append(urllib.request.build_opener(urllib.request.ProxyHandler({"http": proxy, "https": proxy})))
    openers.append(urllib.request.build_opener(urllib.request.ProxyHandler({})))
    return openers


def _fetch_http_detailed(
    url: str,
    timeout: int = 8,
    retries: int = 1,
    retry_delay: float = 0.35,
) -> tuple[int | None, dict[str, str], str, str | None, str | None]:
    openers = _build_openers()
    last_status: int | None = None
    last_hdrs: dict[str, str] = {}
    last_reason: str | None = "conn_error"
    last_error: str | None = "Unknown fetch failure"

    for attempt in range(max(0, retries) + 1):
        for op in openers:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": USER_AGENT, "Accept": "text/html,text/plain;q=0.9,*/*;q=0.1"},
                method="GET",
            )
            try:
                with op.open(req, timeout=timeout) as resp:
                    status = getattr(resp, "status", 200)
                    hdrs = {k.lower(): v for k, v in resp.headers.items()}
                    body = resp.read(MAX_HTML_BYTES).decode("utf-8", errors="replace")
                    return status, hdrs, body, None, None
            except urllib.error.HTTPError as e:
                hdrs = {k.lower(): v for k, v in (e.headers.items() if e.headers else [])}
                if e.code < 500:
                    return e.code, hdrs, "", None, None
                last_status = e.code
                last_hdrs = hdrs
                last_reason = "http_status"
                last_error = f"HTTP {e.code}"
            except Exception as exc:
                last_status = None
                last_hdrs = {}
                last_reason, last_error = _classify_fetch_error(exc)
        if attempt < retries and retry_delay > 0:
            time.sleep(retry_delay)
    return last_status, last_hdrs, "", last_reason, last_error


def _fetch_http(url: str, timeout: int = 8, retries: int = 1) -> tuple[int | None, dict[str, str], str]:
    status, hdrs, body, _, _ = _fetch_http_detailed(url, timeout=timeout, retries=retries)
    return status, hdrs, body


def probe_domain(entry: dict[str, Any]) -> dict[str, Any]:
    domain = str(entry["domain"]).strip().lower()
    cat = str(entry.get("category") or "saas")
    pricing_path = str(entry.get("pricing_path") or "/pricing")
    if "#" in pricing_path:
        pricing_path = pricing_path.split("#", 1)[0] or "/"

    # Step 1: Respect robots.txt strictly before touching / or pricing page
    r_status, _, r_body, _, _ = _fetch_http_detailed(f"https://{domain}/robots.txt", timeout=6, retries=1)
    robots_txt = r_body if r_status == 200 else ""
    home_allowed = detector.is_robots_allowed(robots_txt, "/")
    pricing_allowed = detector.is_robots_allowed(robots_txt, pricing_path)

    if not home_allowed:
        return {
            "domain": domain,
            "category": cat,
            "reachable": False,
            "robots_blocked": True,
            "http_status": None,
            "reason": "robots_blocked",
            "fetch_error": "Disallowed by robots.txt",
            "tech_stack": [],
            "payment_gateways": [],
            "ai_signals": {},
            "price_points": [],
        }

    h_status, h_hdrs, h_body, h_reason, h_error = _fetch_http_detailed(f"https://{domain}/", timeout=8, retries=1)
    p_body = ""
    p_hdrs: dict[str, str] = {}
    if h_status and h_status < 500 and pricing_allowed and pricing_path != "/":
        p_status, p_hdrs, p_txt, _, _ = _fetch_http_detailed(f"https://{domain}{pricing_path}", timeout=8, retries=1)
        if p_status == 200:
            p_body = p_txt

    reachable = h_status is not None and h_status < 500
    merged_hdrs = {**h_hdrs, **p_hdrs}
    detected = detector.detect_stack(merged_hdrs, h_body, p_body) if h_status is not None else {
        "tech_stack": [], "by_category": {}, "payment_gateways": [], "ai_signals": {}, "price_points": [],
    }
    rec: dict[str, Any] = {
        "domain": domain,
        "category": cat,
        "reachable": reachable,
        "robots_blocked": False,
        "http_status": h_status,
        "pricing_checked": bool(p_body),
        "tech_stack": detected["tech_stack"],
        "payment_gateways": detected["payment_gateways"],
        "ai_signals": detected["ai_signals"],
        "price_points": detected["price_points"],
    }
    if not reachable:
        rec["reason"] = h_reason or ("http_status" if h_status is not None else "conn_error")
        rec["fetch_error"] = h_error or (f"HTTP {h_status}" if h_status is not None else "Connection failed")
    return rec


def run_collector(max_workers: int = 8) -> dict[str, Any]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    seed_obj = json.loads(SEEDS_FILE.read_text(encoding="utf-8"))
    seeds = (seed_obj.get("domains") or [])[:MAX_SITES_HARD_CAP]

    records: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        futs = [ex.submit(probe_domain, s) for s in seeds]
        for fut in as_completed(futs):
            records.append(fut.result())
    records.sort(key=lambda r: (not r["reachable"], r["domain"]))

    now_utc = datetime.now(timezone.utc)
    today_cst = shanghai_date_str(now_utc)

    prev_snaps: dict[str, dict[str, Any]] = {}
    if SNAPSHOTS_FILE.exists():
        try:
            loaded = json.loads(SNAPSHOTS_FILE.read_text(encoding="utf-8", errors="replace"))
            if isinstance(loaded, dict):
                prev_snaps = loaded
        except Exception:
            prev_snaps = {}

    diffs_today: list[dict[str, Any]] = []
    for rec in records:
        if not rec["reachable"]:
            continue
        prev = prev_snaps.get(rec["domain"])
        diff = detector.compute_site_diff(prev, rec, today_cst)
        if diff:
            diffs_today.append(diff)
        preserved_prices = (
            prev.get("price_points", [])
            if (rec.get("pricing_checked") is False and isinstance(prev, dict) and prev.get("price_points"))
            else rec["price_points"]
        )
        prev_snaps[rec["domain"]] = {
            "last_seen": today_cst,
            "category": rec["category"],
            "tech_stack": rec["tech_stack"],
            "payment_gateways": rec["payment_gateways"],
            "price_points": preserved_prices,
        }

    SNAPSHOTS_FILE.write_text(json.dumps(prev_snaps, ensure_ascii=False, indent=2), encoding="utf-8")

    existing_diffs: list[dict[str, Any]] = []
    if DIFFS_FILE.exists():
        try:
            loaded_d = json.loads(DIFFS_FILE.read_text(encoding="utf-8", errors="replace"))
            if isinstance(loaded_d, list):
                existing_diffs = [
                    row for row in loaded_d
                    if isinstance(row, dict) and row.get("date") != today_cst
                ]
        except Exception:
            existing_diffs = []
    merged_diffs = (diffs_today + existing_diffs)[:MAX_DIFFS_ARCHIVE]
    DIFFS_FILE.write_text(json.dumps(merged_diffs, ensure_ascii=False, indent=2), encoding="utf-8")

    unreachable_reasons: dict[str, int] = {}
    for rec in records:
        if not rec["reachable"]:
            r_key = str(rec.get("reason") or "conn_error")
            unreachable_reasons[r_key] = unreachable_reasons.get(r_key, 0) + 1

    summary = {
        "date_cst": today_cst,
        "generated_at": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "scanned": len(records),
        "probed_ok": sum(1 for r in records if r["reachable"]),
        "robots_blocked": sum(1 for r in records if r.get("robots_blocked")),
        "unreachable_reasons": unreachable_reasons,
        "with_payment_signal": sum(1 for r in records if r["payment_gateways"]),
        "with_pricing_points": sum(1 for r in records if r["price_points"]),
        "diffs_today": len(diffs_today),
        "diffs_total": len(merged_diffs),
    }
    payload = {
        "schema_version": "stackpulse-v1",
        "generated_at": summary["generated_at"],
        "date_cst": today_cst,
        "summary": summary,
        "disclaimer": DISCLAIMER,
        "sites": records,
    }
    LATEST_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def main() -> int:
    summary = run_collector()
    print(json.dumps(summary, ensure_ascii=False))
    if summary["probed_ok"] <= 0:
        sys.stderr.write("[StackPulse] Fail-closed: 0 sites reachable.\n")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
