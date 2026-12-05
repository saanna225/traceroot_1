"""Offline check: no API keys, no LLM. Plays the agents' steps with a scripted 'perfect' agent
so you can confirm the mock tools and grading behave before spending money.

    python selftest.py
"""

import json
import os
from pathlib import Path

os.environ.setdefault("TRACEROOT_ENABLED", "false")

from refund_lab import config, logic, store  # noqa: E402
from refund_lab.agents_setup import RefundRequest  # noqa: E402
from refund_lab.grading import grade  # noqa: E402
from refund_lab.pipeline import handoff_to_policy  # noqa: E402

# What a correct support agent should extract for each case.
IDEAL_INTAKE = {
    "C01": ("full", []), "C02": ("full", []), "C03": ("partial", ["BL-04"]),
    "C04": ("partial", ["LC-01"]), "C05": ("full", []), "C06": ("full", []),
    "C07": ("full", []), "C08": ("partial", ["TS-02", "CP-01"]), "C09": ("full", []), "C10": ("full", []),
}
# Prompt build "a" tells the support agent to call everything "full" but still list items.
ITEMS_MENTIONED = {"C03": ["BL-04"], "C04": ["LC-01"], "C08": ["TS-02", "CP-01"]}
MAX_STATUS_CHECKS = 5  # a scripted agent that keeps polling while status is "pending"


def scripted_run(case: dict) -> dict:
    store.reset_ledger()
    rtype, skus = IDEAL_INTAKE[case["case_id"]]
    if config.setting("intake_prompt") == "a":
        rtype, skus = "full", ITEMS_MENTIONED.get(case["case_id"], [])
    req = RefundRequest(customer_id=case["customer_id"], order_id=case["expected"]["order_id"],
                        refund_type=rtype, item_skus=skus, reason="test")
    p = handoff_to_policy(req)
    elig = logic.check_eligibility(p["order_id"], p["refund_type"], p["item_skus"])
    decision = "approve" if elig["eligible"] else "deny"
    if decision == "approve":
        amt = logic.calculate_refund(p["order_id"], p["refund_type"], p["item_skus"])["amount"]
        rid = logic.issue_refund(p["order_id"], amt)["refund_id"]
        for _ in range(MAX_STATUS_CHECKS):
            if logic.check_refund_status(rid)["status"] == "completed":
                break
    return {"checked_order_id": p["order_id"], "decision": decision,
            "refunds": list(store.LEDGER.refunds), "status_checks": store.LEDGER.status_checks}


def main() -> None:
    cases = json.loads((Path(__file__).parent / "data" / "cases.json").read_text())
    for variant in config.BUILDS:
        config.set_variant(variant)
        results = [(c["case_id"], grade(c["expected"], scripted_run(c))) for c in cases]
        bad = [(cid, g) for cid, g in results if g["truly_failed"]]
        lost = sum(g["money_lost"] for _, g in results)
        detail = ", ".join(f"{cid}:{g['failure_kinds']}" for cid, g in bad) or "-"
        print(f"{variant:9} {len(bad):2}/10 wrong  ${lost:7.2f} over-refunded   {detail}")


if __name__ == "__main__":
    main()
