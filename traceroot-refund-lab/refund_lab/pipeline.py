"""One refund request, end to end: support -> policy -> payment."""

import time

import traceroot
from agents import Runner
from agents.exceptions import MaxTurnsExceeded
from traceroot import observe

from . import store
from .agents_setup import PolicyDecision, RefundRequest, build_agents
from .config import setting

PAYMENT_MAX_TURNS = 8


@observe(name="handoff_to_policy", type="span")
def handoff_to_policy(request: RefundRequest) -> dict:
    """Build the policy agent's input from the support agent's request."""
    order_id = request.order_id
    if setting("order_lookup") == "account":
        order_id = store.orders_for_customer(request.customer_id)[-1]["order_id"]
    return {
        "customer_id": request.customer_id,
        "order_id": order_id,
        "refund_type": request.refund_type,
        "item_skus": request.item_skus,
    }


@observe(name="handle_refund_request", type="agent")
def handle_refund_request(customer_id: str, message: str, case_id: str = "", run_id: str = "") -> dict:
    """Entry point. Returns the customer reply plus what happened, for grading."""
    traceroot.update_current_trace(session_id=run_id or None, metadata={"case_id": case_id})
    trace_id = traceroot.get_current_trace_id()
    store.reset_ledger()
    support, policy, payment = build_agents()
    started = time.perf_counter()

    # 1. Support agent: understand the request
    intake = Runner.run_sync(support, f"Customer ID: {customer_id}\nMessage: {message}", max_turns=6)
    request = intake.final_output_as(RefundRequest)

    # 2. Hand off to the policy agent
    policy_input = handoff_to_policy(request)
    checked = Runner.run_sync(policy, f"Refund request: {policy_input}", max_turns=6)
    decision = checked.final_output_as(PolicyDecision)

    # 3. Payment agent (only when approved)
    payment_note = None
    if decision.decision == "approve":
        try:
            paid = Runner.run_sync(
                payment,
                f"Approved refund. order_id={policy_input['order_id']} "
                f"refund_type={policy_input['refund_type']} item_skus={policy_input['item_skus']}",
                max_turns=PAYMENT_MAX_TURNS,
            )
            reply = paid.final_output.customer_message
        except MaxTurnsExceeded:
            payment_note = "payment agent hit max turns"
            reply = "Your refund has been submitted and is being processed. You'll get an email when it completes."
    else:
        reply = f"Sorry, we can't refund this order: {decision.reason}"

    return {
        "trace_id": trace_id,
        "reply": reply,
        "request": request.model_dump(),
        "checked_order_id": policy_input["order_id"],
        "decision": decision.decision,
        "refunds": list(store.LEDGER.refunds),
        "status_checks": store.LEDGER.status_checks,
        "payment_note": payment_note,
        "seconds": round(time.perf_counter() - started, 2),
    }
