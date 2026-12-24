"""StackPulse (09 · #27) Weekly Audit Summary Generator."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT_DIR = Path(__file__).resolve().parent.parent
METRICS_FILE = ROOT_DIR / "reports" / "metrics.jsonl"
WEEKLY_DIR = ROOT_DIR / "reports" / "weekly"
SHANGHAI_TZ = timezone(timedelta(hours=8))


def main() -> int:
    WEEKLY_DIR.mkdir(parents=True, exist_ok=True)
    rows = []
    if METRICS_FILE.exists():
        for ln in METRICS_FILE.read_text(encoding="utf-8", errors="replace").splitlines():
            if ln.strip():
                try:
                    rows.append(json.loads(ln))
                except Exception:
                    pass
    recent = rows[-7:]
    today = datetime.now(SHANGHAI_TZ).strftime("%Y-%m-%d")
    ok_cnt = sum(1 for r in recent if r.get("status") == "OK")
    out = WEEKLY_DIR / f"{today}_weekly.md"
    out.write_text(
        f"# StackPulse（09 · #27）周度复盘（{today}）\n\n"
        f"- 近 7 次运行通过：`{ok_cnt} / {len(recent)}`\n"
        f"- 最新可达站点：`{recent[-1].get('sp_probed_ok', 0) if recent else 0}` / `{recent[-1].get('sp_scanned', 0) if recent else 0}`\n",
        encoding="utf-8",
    )
    print(json.dumps({"ok": True, "report_path": str(out), "runs_checked": len(recent)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
