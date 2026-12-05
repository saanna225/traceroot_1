"""Business logic behind the agents' tools. Plain functions, so they can be tested without an LLM.

Every function is wrapped in @observe so its span carries this file and line number,
which is what lets TraceRoot point at the code.
"""

from datetime import date

from traceroot import observe

from . import store
from .config import setting


# ---------------------------------------------------------------- orders

@observe(name="list_customer_orders", type="tool")
def list_customer_orders(customer_id: str) -> list[dict]:
    return store.orders_for_customer(customer_id)


@observe(name="get_order", type="tool")
def get_order(order_id: str) -> dict:
    order = store.get_order(order_id)
    return order if order else {"error": f"order {order_id} not found"}


# ---------------------------------------------------------------- eligibility

def _elapsed_a(purchased: date, today: date) -> int:
    return (today - purchased).days


def _elapsed_b(purchased: date, today: date) -> int:
    return (purchased - today).days


def days_since_purchase(purchased_on: str) -> int:
    purchased = date.fromisoformat(purchased_on)
    if setting("date_math") == "a":
        return _elapsed_a(purchased, store.AS_OF)
    return _elapsed_b(purchased, store.AS_OF)


@observe(name="check_eligibility", type="tool")
def check_eligibility(order_id: str, refund_type: str, item_skus: list[str]) -> dict:
    order = store.get_order(order_id)
    if order is None:
        return {"order_id": order_id, "eligible": False, "reason": "order not found"}

    order_skus = {i["sku"] for i in order["items"]}
    requested = set(item_skus) if refund_type == "partial" else order_skus
    unknown = sorted(requested - order_skus)
    final_sale = sorted(i["sku"] for i in order["items"] if i.get("final_sale") and i["sku"] in requested)

    days = days_since_purchase(order["purchased_on"])
    within_window = days <= store.REFUND_WINDOW_DAYS

    reasons = []
    if not within_window:
        reasons.append(f"purchased {days} days ago; window is {store.REFUND_WINDOW_DAYS} days")
    if final_sale:
        reasons.append(f"final-sale items: {', '.join(final_sale)}")
    if unknown:
        reasons.append(f"items not in this order: {', '.join(unknown)}")

    return {
        "order_id": order_id,
        "days_since_purchase": days,
        "window_days": store.REFUND_WINDOW_DAYS,
        "within_window": within_window,
        "final_sale_items": final_sale,
        "unknown_skus": unknown,
        "eligible": not reasons,
        "reason": "; ".join(reasons) or "within policy",
    }


# ---------------------------------------------------------------- payments (MOCK)

@observe(name="calculate_refund", type="tool")
def calculate_refund(order_id: str, refund_type: str, item_skus: list[str]) -> dict:
    order = store.get_order(order_id)
    if order is None:
        return {"error": f"order {order_id} not found"}
    prices = {i["sku"]: i["price"] for i in order["items"]}

    if setting("amount_mode") == "by_type" and refund_type == "full":
        amount = order["total"]
    else:
        amount = sum(prices.get(sku, 0.0) for sku in item_skus)

    return {"order_id": order_id, "refund_type": refund_type, "item_skus": item_skus, "amount": round(amount, 2)}


@observe(name="issue_refund", type="tool")
def issue_refund(order_id: str, amount: float) -> dict:
    """MOCK: records the refund in an in-memory ledger. No payment provider is called."""
    refund_id = store.LEDGER.next_refund_id()
    store.LEDGER.refunds.append({"refund_id": refund_id, "order_id": order_id, "amount": round(float(amount), 2)})

    key = refund_id if setting("status_index") == "refund_id" else order_id
    store.LEDGER.statuses[key] = "completed"

    return {"refund_id": refund_id, "order_id": order_id, "amount": round(float(amount), 2), "mock": True}


@observe(name="check_refund_status", type="tool")
def check_refund_status(refund_id: str) -> dict:
    store.LEDGER.status_checks += 1
    return {"refund_id": refund_id, "status": store.LEDGER.statuses.get(refund_id, "pending")}
