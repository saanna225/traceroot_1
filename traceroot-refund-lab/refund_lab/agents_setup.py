"""The three agents (OpenAI Agents SDK) and their tools."""

from typing import Literal

from agents import Agent, ModelSettings, function_tool
from pydantic import BaseModel

from . import logic, prompts
from .config import MODEL


# ---------------------------------------------------------------- structured outputs

class RefundRequest(BaseModel):
    customer_id: str
    order_id: str
    refund_type: Literal["full", "partial"]
    item_skus: list[str]
    reason: str


class PolicyDecision(BaseModel):
    order_id: str
    decision: Literal["approve", "deny"]
    reason: str


class PaymentResult(BaseModel):
    refund_id: str
    amount: float
    status: str
    customer_message: str


# ---------------------------------------------------------------- tools

@function_tool
def list_customer_orders(customer_id: str) -> list[dict]:
    """List a customer's orders with item SKUs, names and prices."""
    return logic.list_customer_orders(customer_id)


@function_tool
def check_eligibility(order_id: str, refund_type: str, item_skus: list[str]) -> dict:
    """Check refund eligibility for an order against the refund policy.

    Args:
        order_id: The order to check.
        refund_type: "full" or "partial".
        item_skus: SKUs being refunded (used for partial refunds).
    """
    return logic.check_eligibility(order_id, refund_type, item_skus)


@function_tool
def calculate_refund(order_id: str, refund_type: str, item_skus: list[str]) -> dict:
    """Calculate the refund amount.

    Args:
        order_id: The order being refunded.
        refund_type: "full" or "partial".
        item_skus: SKUs being refunded (used for partial refunds).
    """
    return logic.calculate_refund(order_id, refund_type, item_skus)


@function_tool
def issue_refund(order_id: str, amount: float) -> dict:
    """MOCK: issue a refund. Records it in a test ledger; no real payment happens."""
    return logic.issue_refund(order_id, amount)


@function_tool
def check_refund_status(refund_id: str) -> dict:
    """Look up the status of a refund by refund_id."""
    return logic.check_refund_status(refund_id)


# ---------------------------------------------------------------- agents

def _settings() -> ModelSettings:
    # Low temperature keeps repeated runs comparable.
    return ModelSettings(temperature=0)


def build_agents() -> tuple[Agent, Agent, Agent]:
    support = Agent(
        name="Support agent",
        instructions=prompts.intake_instructions(),
        model=MODEL,
        model_settings=_settings(),
        tools=[list_customer_orders],
        output_type=RefundRequest,
    )
    policy = Agent(
        name="Policy agent",
        instructions=prompts.POLICY,
        model=MODEL,
        model_settings=_settings(),
        tools=[check_eligibility],
        output_type=PolicyDecision,
    )
    payment = Agent(
        name="Payment agent",
        instructions=prompts.PAYMENT,
        model=MODEL,
        model_settings=_settings(),
        tools=[calculate_refund, issue_refund, check_refund_status],
        output_type=PaymentResult,
    )
    return support, policy, payment
