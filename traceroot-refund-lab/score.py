"""Score TraceRoot against ground truth, from results/detections.csv.

Fill in detector_flagged (y/n) for every row you reviewed. Optional columns:
agent_correct, root_cause_found, code_location_correct (y/n), investigation_minutes (number).
Rows with detector_flagged left blank are skipped.

    python score.py                 # all rows
    python score.py --run-id <id>   # one batch
"""

import argparse
import csv
from collections import defaultdict
from pathlib import Path

PATH = Path(__file__).resolve().parent / "results" / "detections.csv"


def yes(v: str) -> bool | None:
    v = (v or "").strip().lower()
    if v in {"y", "yes", "true", "1"}:
        return True
    if v in {"n", "no", "false", "0"}:
        return False
    return None


def pct(a: int, b: int) -> str:
    return f"{100 * a / b:.0f}%" if b else "n/a"


def report(label: str, rows: list[dict]) -> None:
    tp = fp = fn = tn = 0
    for r in rows:
        truth, flag = yes(r["truly_failed"]), yes(r["detector_flagged"])
        if truth and flag:
            tp += 1
        elif not truth and flag:
            fp += 1
        elif truth and not flag:
            fn += 1
        else:
            tn += 1
    n = tp + fp + fn + tn
    print(f"\n{label}  ({n} runs scored)")
    print(f"  TP {tp}  FP {fp}  FN {fn}  TN {tn}")
    print(f"  accuracy {pct(tp + tn, n)}   precision {pct(tp, tp + fp)}   "
          f"recall {pct(tp, tp + fn)}   false-positive rate {pct(fp, fp + tn)}")

    for col in ("agent_correct", "root_cause_found", "code_location_correct"):
        vals = [yes(r.get(col, "")) for r in rows if yes(r["truly_failed"])]
        vals = [v for v in vals if v is not None]
        if vals:
            print(f"  {col}: {sum(vals)}/{len(vals)} ({pct(sum(vals), len(vals))})")
    mins = [float(r["investigation_minutes"]) for r in rows if (r.get("investigation_minutes") or "").strip()]
    if mins:
        print(f"  investigation time: mean {sum(mins) / len(mins):.1f} min, "
              f"min {min(mins):.1f}, max {max(mins):.1f} (n={len(mins)})")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--run-id")
    args = p.parse_args()

    with PATH.open(encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f)
                if yes(r["detector_flagged"]) is not None and (not args.run_id or r["run_id"] == args.run_id)]
    if not rows:
        print("No scored rows yet. Fill in detector_flagged (y/n) in results/detections.csv.")
        return

    report("ALL VARIANTS", rows)
    by_variant = defaultdict(list)
    for r in rows:
        by_variant[r["variant"]].append(r)
    for v in sorted(by_variant):
        report(f"variant {v}", by_variant[v])


if __name__ == "__main__":
    main()
