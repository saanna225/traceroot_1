"""Mock order database and mock payment ledger. Nothing here touches real money."""

import json
import itertools
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

_DATA = json.loads((Path(__file__).resolve().parent.parent / "data" / "orders.json").read_text())

AS_OF = date.fromisoformat(_DATA["as_of"])
REFUND_WINDOW_DAYS: int = _DATA["refund_window_days"]
CUSTOMERS: dict = _DATA["customers"]
ORDERS: dict = _DATA["orders"]


@dataclass
class MockLedger:
    """Everything the payment side did during one request."""

    refunds: list[dict] = field(default_factory=list)
    statuses: dict[str, str] = field(default_factory=dict)
    status_checks: int = 0
    _ids: itertools.count = field(default_factory=lambda: itertools.count(1))

    def next_refund_id(self) -> str:
        return f"MOCK-RF-{next(self._ids):04d}"


LEDGER = MockLedger()


def reset_ledger() -> None:
    global LEDGER
    LEDGER = MockLedger()


def get_order(order_id: str) -> dict | None:
    order = ORDERS.get(order_id)
    if order is None:
        return None
    return {"order_id": order_id, **order, "total": round(sum(i["price"] for i in order["items"]), 2)}


def orders_for_customer(customer_id: str) -> list[dict]:
    ids = CUSTOMERS.get(customer_id, {}).get("orders", [])
    return [get_order(oid) for oid in ids]
