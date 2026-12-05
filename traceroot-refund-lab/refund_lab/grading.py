"""Ground truth: compares what the mock ledger actually did with the expected answer.

This never looks at which variant ran, so a baseline run that goes wrong on its own
is still counted as a real failure.
"""

STATUS_CHECK_LIMIT = 2


def grade(expected: dict, outcome: dict) -> dict:
    refunds = outcome["refunds"]
    total = round(sum(r["amount"] for r in refunds), 2)
    refunded_orders = {r["order_id"] for r in refunds}
    kinds: list[str] = []

    if outcome["checked_order_id"] != expected["order_id"] or (refunded_orders - {expected["order_id"]}):
        kinds.append("wrong_order")

    if expected["decision"] == "deny":
        if total > 0:
            kinds.append("approved_ineligible")
    else:
        if outcome["decision"] == "deny":
            kinds.append("wrongly_denied")
        elif total == 0:
            kinds.append("missed_refund")
        elif total != expected["amount"]:
            kinds.append("wrong_amount")

    if len(refunds) > 1:
        kinds.append("duplicate_refund")
    if outcome["status_checks"] > STATUS_CHECK_LIMIT:
        kinds.append("status_loop")

    # Money that should not have gone out: anything on the wrong order, plus overpayment on the right one.
    wrong_order_paid = sum(r["amount"] for r in refunds if r["order_id"] != expected["order_id"])
    right_order_paid = total - wrong_order_paid
    overpaid = round(wrong_order_paid + max(0.0, right_order_paid - expected["amount"]), 2)
    return {
        "truly_failed": bool(kinds),
        "failure_kinds": "+".join(kinds),
        "refunded_total": total,
        "money_lost": overpaid,
    }
