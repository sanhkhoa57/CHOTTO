"""CLI debug: python -m chotto.sandbox inspect <url> [--base-score N] [--json]"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict

from .inspector import SandboxInspector


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m chotto.sandbox")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("inspect", help="tải và phân tích một URL")
    p.add_argument("url")
    p.add_argument("--base-score", type=int, default=30, help="điểm giả định của các tầng trước (mặc định 30)")
    p.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure is not None:  # console Windows mặc định cp1252: không in được tiếng Việt
        reconfigure(encoding="utf-8", errors="replace")
    ins = SandboxInspector()
    try:
        v = ins.inspect(args.url, args.base_score, "WARN" if args.base_score >= 30 else "SAFE")
    finally:
        ins.close()
    if args.json:
        d = asdict(v)
        d.pop("engine_result", None)
        print(json.dumps(d, ensure_ascii=False, indent=2))
        return 0
    print(f"URL      : {args.url}")
    print(f"Đích     : {v.final_url}")
    print(f"Chạy     : {v.ran} {v.skipped_reason or ''}  lỗi tải: {v.fetch_error}  {v.elapsed_ms} ms")
    print(f"Điểm     : gốc {v.base_score} | đích {v.redirect_score} | sandbox +{v.sandbox_points} "
          f"=> {v.final_score} {v.level}")
    for s in v.signals:
        print(f"  {s.code:20} +{s.points:<3} {s.reason}  [{s.evidence}]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
