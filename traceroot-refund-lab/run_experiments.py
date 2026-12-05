"""Run refund cases against one or more variants and record ground truth.

Examples:
    python run_experiments.py --variants baseline
    python run_experiments.py --variants baseline v1 --repeats 2
    python run_experiments.py --variants v4 --cases C03 C08

Writes:
    results/runs.csv        one row per run, with ground truth (what really happened)
    results/detections.csv  same runs, with blank columns you fill in from TraceRoot
"""

import argparse
import csv
import json
import os
import sys
import uuid
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")

import traceroot  # noqa: E402
from traceroot import Integration  # noqa: E402

from refund_lab import config  # noqa: E402
from refund_lab.grading import grade  # noqa: E402
from refund_lab.pipeline import handle_refund_request  # noqa: E402

RESULTS = ROOT / "results"
RUN_FIELDS = [
    "run_id", "started_at", "variant", "case_id", "repeat", "trace_id",
    "expected_decision", "expected_order_id", "expected_amount",
    "decision", "checked_order_id", "refunded_total", "refund_count", "status_checks",
    "truly_failed", "failure_kinds", "money_lost", "seconds", "error", "reply",
]
DETECTION_FIELDS = [
    "run_id", "variant", "case_id", "repeat", "trace_id", "truly_failed", "failure_kinds",
    # fill these in from TraceRoot:
    "detector_flagged", "detector_name", "blamed_agent", "agent_correct",
    "root_cause_found", "code_location_correct", "investigation_minutes", "screenshot", "notes",
]


def append_rows(path: Path, fields: list[str], rows: list[dict]) -> None:
    new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        if new:
            w.writeheader()
        w.writerows(rows)


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--variants", nargs="+", default=["baseline"], choices=list(config.BUILDS))
    p.add_argument("--cases", nargs="+", default=None, help="case IDs, default all")
    p.add_argument("--repeats", type=int, default=1)
    args = p.parse_args()

    if not os.getenv("OPENAI_API_KEY"):
        print("OPENAI_API_KEY is not set. Copy .env.example to .env and fill it in.")
        return 1
    if os.getenv("TRACEROOT_API_KEY"):
        traceroot.initialize(integrations=[Integration.OPENAI_AGENTS])
    else:
        print("TRACEROOT_API_KEY not set: running without sending traces.\n")

    cases = json.loads((ROOT / "data" / "cases.json").read_text())
    if args.cases:
        cases = [c for c in cases if c["case_id"] in set(args.cases)]

    RESULTS.mkdir(exist_ok=True)
    run_id = datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
    rows: list[dict] = []

    for variant in args.variants:
        config.set_variant(variant)
        for rep in range(1, args.repeats + 1):
            for case in cases:
                exp = case["expected"]
                row = {
                    "run_id": run_id, "started_at": datetime.now().isoformat(timespec="seconds"),
                    "variant": variant, "case_id": case["case_id"], "repeat": rep,
                    "expected_decision": exp["decision"], "expected_order_id": exp["order_id"],
                    "expected_amount": exp["amount"], "error": "",
                }
                try:
                    out = handle_refund_request(case["customer_id"], case["message"],
                                                case_id=case["case_id"], run_id=run_id)
                    g = grade(exp, out)
                    row.update({
                        "trace_id": out["trace_id"], "decision": out["decision"],
                        "checked_order_id": out["checked_order_id"],
                        "refunded_total": g["refunded_total"], "refund_count": len(out["refunds"]),
                        "status_checks": out["status_checks"], "truly_failed": g["truly_failed"],
                        "failure_kinds": g["failure_kinds"], "money_lost": g["money_lost"],
                        "seconds": out["seconds"], "reply": out["reply"],
                    })
                except Exception as e:  # an exception is a *visible* failure, recorded separately
                    row.update({"truly_failed": True, "failure_kinds": "exception", "error": repr(e)[:300]})
                rows.append(row)
                mark = "FAIL" if row["truly_failed"] else "ok  "
                print(f"{variant:9} {case['case_id']} r{rep}  {mark} {row.get('failure_kinds') or ''}"
                      f"  refunded=${row.get('refunded_total', 0)}  trace={row.get('trace_id') or '-'}")

    traceroot.flush()
    append_rows(RESULTS / "runs.csv", RUN_FIELDS, rows)
    append_rows(RESULTS / "detections.csv", DETECTION_FIELDS, rows)

    print("\nSummary (ground truth)")
    for variant in args.variants:
        vr = [r for r in rows if r["variant"] == variant]
        failed = sum(1 for r in vr if r["truly_failed"])
        lost = sum(float(r.get("money_lost") or 0) for r in vr)
        errors = sum(1 for r in vr if r["error"])
        print(f"  {variant:9} {failed}/{len(vr)} runs wrong, ${lost:.2f} over-refunded, {errors} raised errors")
    print(f"\nrun_id {run_id} -> results/runs.csv and results/detections.csv")
    traceroot.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
