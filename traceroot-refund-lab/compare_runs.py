"""Before/after check for a fix: per-case pass/fail between two variants (or two run_ids).

    python compare_runs.py v4 v5          # latest runs of each variant
    python compare_runs.py v4 baseline

Prints which cases got fixed, which regressed, and which stayed the same.
"""

import csv
import sys
from pathlib import Path

PATH = Path(__file__).resolve().parent / "results" / "runs.csv"


def latest(rows: list[dict], key: str) -> dict[str, bool]:
    """case_id -> passed, using the most recent run_id that matches key (variant or run_id)."""
    match = [r for r in rows if key in (r["variant"], r["run_id"])]
    if not match:
        sys.exit(f"No runs found for {key!r}")
    last_run = max(r["run_id"] for r in match)
    out: dict[str, list[bool]] = {}
    for r in match:
        if r["run_id"] == last_run:
            out.setdefault(r["case_id"], []).append(r["truly_failed"] != "True")
    return {c: all(v) for c, v in out.items()}


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    with PATH.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    before, after = latest(rows, sys.argv[1]), latest(rows, sys.argv[2])

    fixed = regressed = 0
    print(f"{'case':6} {sys.argv[1]:>10} {sys.argv[2]:>10}")
    for case in sorted(set(before) | set(after)):
        b, a = before.get(case), after.get(case)
        tag = ""
        if b is False and a is True:
            tag, fixed = "FIXED", fixed + 1
        elif b is True and a is False:
            tag, regressed = "REGRESSED", regressed + 1
        fmt = lambda x: "-" if x is None else ("pass" if x else "FAIL")  # noqa: E731
        print(f"{case:6} {fmt(b):>10} {fmt(a):>10}  {tag}")
    print(f"\n{fixed} fixed, {regressed} regressed")


if __name__ == "__main__":
    main()
