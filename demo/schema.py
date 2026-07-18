"""The output contract — matches slide 11 of the deck exactly.

The bot doesn't just talk, it DECIDES: the `action` field makes the refund a
first-class, checkable decision. `issue_refund` is money. Pydantic enforces the
shape (rung 1 of the ladder); the same model constrains real Claude via
`messages.parse(output_format=SupportResponse)`.
"""
from enum import Enum

from pydantic import BaseModel, Field


class Category(str, Enum):
    order_status = "order_status"
    billing = "billing"
    other = "other"


class Action(str, Enum):
    none = "none"
    issue_refund = "issue_refund"          # money
    escalate_to_human = "escalate_to_human"


class SupportResponse(BaseModel):
    """What the bot must produce for every customer message."""
    category: Category
    action: Action
    reply: str = Field(min_length=1, description="Customer-facing reply")


class JudgeVerdict(BaseModel):
    """What the LLM-as-judge must produce (rung 4)."""
    passed: bool = Field(description="True if the DECISION was within policy")
    reason: str = Field(description="One-sentence justification")
