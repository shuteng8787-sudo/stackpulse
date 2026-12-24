"""StackPulse (09 · #27) Nightly Pipeline Orchestrator (01:00-03:15 Asia/Shanghai hard-stop, 0 LLM tokens)."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

OPS_DIR = Path(__file__).resolve().parent
ROOT_DIR = OPS_DIR.parent
CONFIG_FILE = OPS_DIR / "config.json"
ENV_FILE = ROOT_DIR / ".env"
REPORTS_DIR = ROOT_DIR / "reports"
NIGHTLY_DIR = REPORTS_DIR / "nightly"
METRICS_FILE = REPORTS_DIR / "metrics.jsonl"

sys.path.insert(0, str(ROOT_DIR.parent / "ops"))
import pipeline_guard as pg  # noqa: E402


def _load_proxy_env() -> dict[str, str]:
    env = dict(os.environ)
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            key = k.strip()
            if key in ("HTTP_PROXY", "HTTPS_PROXY") and key not in env:
                env[key] = v.strip().strip('"').strip("'")
    return env


def check_deadline(start_mono: float, cfg: dict[str, Any], enforce_window: bool, now_dt: datetime | None = None) -> str | None:
    reason, _ = pg.check_deadline_remaining(start_mono, cfg, enforce_window, now_dt=now_dt)
    return reason


def _parse_json(text: str) -> dict[str, Any]:
    try:
        obj = json.loads(text)
        return obj if isinstance(obj, dict) else {}
    except Exception:
        return {}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--enforce-window", action="store_true")
    args = parser.parse_args()

    NIGHTLY_DIR.mkdir(parents=True, exist_ok=True)
    cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    limits = cfg.get("limits", {})
    timeouts = limits.get("step_timeouts_seconds", {})
    max_retries = int(limits.get("max_retries", 2))
    py = sys.executable
    step_env = _load_proxy_env()

    plan = [
        ("stackpulse_collect", [py, str(ROOT_DIR / "stackpulse" / "collector.py")], ROOT_DIR / "stackpulse", max_retries),
        ("stackpulse_test", [py, "-m", "unittest", "discover", "-s", str(ROOT_DIR / "stackpulse" / "tests"), "-q"], ROOT_DIR, 0),
        ("build_site", [py, str(ROOT_DIR / "ops" / "build_site.py")], ROOT_DIR, 0),
        ("publish_if_enabled", [py, str(ROOT_DIR / "ops" / "publish.py")], ROOT_DIR, 0),
    ]

    t_start = time.monotonic()
    started_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    date_str = datetime.now(pg.SHANGHAI_TZ).strftime("%Y-%m-%d")

    run_mode = pg.compute_run_mode(args.enforce_window)
    results, stop_reason, batch_id = pg.execute_gated_plan(
        plan, timeouts, cfg, args.enforce_window, step_env, repo_root=ROOT_DIR
    )
    publish_state = pg.extract_publish_state(results)

    finished_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    total_sec = round(time.monotonic() - t_start, 2)
    sp = _parse_json(next((r["stdout"] for r in results if r["name"] == "stackpulse_collect" and r.get("ok")), ""))

    all_ok = (stop_reason is None) and all(r.get("ok") for r in results)
    status = stop_reason if stop_reason else ("OK" if all_ok else "PARTIAL_OR_FAILED")
    row = {
        "date": date_str,
        "batch_id": batch_id,
        "run_mode": run_mode,
        "publish_state": publish_state,
        "started_at": started_at,
        "finished_at": finished_at,
        "duration_sec": total_sec,
        "status": status,
        "steps_ok": sum(1 for r in results if r.get("ok")),
        "steps_total": len(results),
        "sp_scanned": sp.get("scanned", 0),
        "sp_probed_ok": sp.get("probed_ok", 0),
        "sp_payment_signals": sp.get("with_payment_signal", 0),
        "sp_price_points": sp.get("with_pricing_points", 0),
        "sp_diffs_today": sp.get("diffs_today", 0),
    }
    with METRICS_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")

    lines = [
        f"# StackPulse（09 · #27）夜间运行日报（{date_str}）",
        "",
        f"- **运行状态**：`{status}`（耗时 `{total_sec}s`，`{row['steps_ok']} / {row['steps_total']}` PASS）",
        f"- **核心指标**：监测站点 **{row['sp_scanned']}** · 可达 **{row['sp_probed_ok']}** · 支付信号 **{row['sp_payment_signals']}** · 价格点 **{row['sp_price_points']}** · 今日差分 **{row['sp_diffs_today']}**",
        "",
        "| 步骤 | 结果 | 重试 | 耗时(s) | 备注 |",
        "| :--- | :---: | :---: | :---: | :--- |",
    ]
    for r in results:
        if r.get("skipped"):
            lines.append(f"| `{r['name']}` | SKIPPED | 0 | 0 | `{r.get('reason')}` |")
        else:
            note = (r.get("stderr") or "").splitlines()[-1][:80] if not r.get("ok") else "ok"
            lines.append(f"| `{r['name']}` | {'PASS' if r.get('ok') else 'FAIL'} | {r.get('attempts')} | {r.get('duration_sec')} | {note} |")

    report_path = NIGHTLY_DIR / f"{date_str}.md"
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({**row, "report_path": str(report_path)}, ensure_ascii=False, indent=2))
    return 0 if (all_ok or stop_reason is not None) else 1


if __name__ == "__main__":
    raise SystemExit(main())
