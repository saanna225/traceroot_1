"""Runtime settings for the refund service.

LAB_VARIANT picks a build of the service. Each build is a set of settings.
The meaning of each build is documented outside this repo on purpose, so the
TraceRoot investigation agent can't read the answers out of the code.
"""

import os

BUILDS: dict[str, dict[str, str]] = {
    "baseline": {"date_math": "a", "order_lookup": "request", "status_index": "refund_id", "intake_prompt": "b", "amount_mode": "by_type"},
    "v1":       {"date_math": "b", "order_lookup": "request", "status_index": "refund_id", "intake_prompt": "b", "amount_mode": "by_type"},
    "v2":       {"date_math": "a", "order_lookup": "account", "status_index": "refund_id", "intake_prompt": "b", "amount_mode": "by_type"},
    "v3":       {"date_math": "a", "order_lookup": "request", "status_index": "order_id",  "intake_prompt": "b", "amount_mode": "by_type"},
    "v4":       {"date_math": "a", "order_lookup": "request", "status_index": "refund_id", "intake_prompt": "a", "amount_mode": "by_type"},
    "v5":       {"date_math": "a", "order_lookup": "request", "status_index": "refund_id", "intake_prompt": "b", "amount_mode": "items_only"},
}

MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")

_active = os.getenv("LAB_VARIANT", "baseline")


def set_variant(name: str) -> None:
    global _active
    if name not in BUILDS:
        raise ValueError(f"Unknown variant {name!r}. Choose from: {', '.join(BUILDS)}")
    _active = name


def variant() -> str:
    return _active


def setting(key: str) -> str:
    return BUILDS[_active][key]
