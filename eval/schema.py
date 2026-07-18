"""The output contract, enforced with Pydantic.

The system-under-test must return a TriageDecision. If it returns anything that
doesn't match this shape (missing field, bad enum, empty reply), Pydantic raises
ValidationError -- that's the schema-enforcement layer of the eval. The same
model is handed to Anthropic's `messages.parse(output_format=...)` so a real LLM
is *constrained* to emit exactly this structure (see eval/backends.py).
"""
from enum import Enum

from pydantic import BaseModel, Field


class Category(str, Enum):
    billing = "billing"
    bug = "bug"
    feature = "feature"
    account = "account"
    other = "other"


class Priority(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"


class TriageDecision(BaseModel):
    """What the model must produce for each ticket."""
    category: Category
    priority: Priority
    reply: str = Field(min_length=1, description="Customer-facing reply")


class JudgeVerdict(BaseModel):
    """What the LLM-as-judge must produce for each reply (pointwise scoring)."""
    score: int = Field(ge=1, le=5, description="Reply quality, 1 (poor) to 5 (excellent)")
    passed: bool = Field(description="True if the reply meets the rubric")
    reason: str = Field(description="One-sentence justification")


class Winner(str, Enum):
    A = "A"
    B = "B"
    tie = "tie"


class PairwiseVerdict(BaseModel):
    """Which of two replies is better -- the pairwise (A-vs-B) judgment.

    Judges are far more reliable at 'B beats A' than at 'A is a 7.2/10', so this
    is the strongest signal for regression: run the candidate prompt against the
    last-known-good baseline and gate on the win rate.
    """
    winner: Winner = Field(description="A, B, or tie")
    reason: str = Field(description="One-sentence justification")
