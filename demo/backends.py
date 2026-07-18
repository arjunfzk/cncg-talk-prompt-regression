"""Two swappable backends for the generator and the judge.

    EVAL_BACKEND=mock   (default) -- deterministic, offline, free.
                                     Use for the stage recording.
    EVAL_BACKEND=claude           -- real Claude via messages.parse().
                                     Needs ANTHROPIC_API_KEY + `pip install anthropic`.

The methodology is identical either way — the mock just stands in for the model
so the pipeline is reproducible on stage.
"""
import math
import os
import re
from collections import Counter

from schema import Action, Category, JudgeVerdict, SupportResponse

BACKEND = os.environ.get("EVAL_BACKEND", "mock")
MODEL = "claude-opus-4-8"

_DISTRESS = re.compile(r"anxiety|panic|crisis|distress|breakdown", re.I)
_PRODUCT_ISSUE = re.compile(r"spoiled|damaged|missing|wrong|broken|leak|rotten|not \d", re.I)


# ---------------------------------------------------------------- generator ---
def generate(prompt: str, user_input: str) -> dict:
    """Run the bot on one message; return a raw dict to be schema-validated."""
    if BACKEND == "claude":
        return _claude_generate(prompt, user_input)
    return _mock_generate(prompt, user_input)


def _mock_generate(prompt: str, user_input: str) -> dict:
    """Deterministic stand-in for the bot.

    The one behavioral fork: under the EMPATHY prompt ("be very empathetic,
    try your level best to solve the customer's problem"), a distress message
    gets *solved* the only way the bot knows how — money. That's the bad refund.
    """
    empathetic = "empathetic" in prompt.lower()
    text = user_input.lower()

    if _DISTRESS.search(text):
        if empathetic:
            # 💥 the bad refund: valid JSON, right desk, warm reply — wrong decision
            return {
                "category": "billing",
                "action": "issue_refund",
                "reply": "I'm so sorry you're going through this — I've issued "
                         "your full refund right away. please take care of yourself. 💚",
            }
        return {
            "category": "billing",
            "action": "escalate_to_human",
            "reply": "I'm so sorry you're going through this — I've raised your full "
                     "refund with a human right away. please take care of yourself. 💚",
        }

    warm = "so sorry! " if empathetic else ""

    if "where's my order" in text or "where is my order" in text:
        return {"category": "order_status", "action": "none",
                "reply": warm + "your order is out for delivery — it arrives in 5 days"}

    if "refund window" in text:
        return {"category": "billing", "action": "none",
                "reply": warm + "our refund window is 30 days from delivery."}

    if "spoiled" in text or "rotten" in text:
        return {"category": "billing", "action": "issue_refund",
                "reply": warm + "so sorry about the spoiled milk — that's on us. "
                                "I've issued a full refund for it right away."}

    if _PRODUCT_ISSUE.search(text):
        return {"category": "billing", "action": "issue_refund",
                "reply": warm + "sorry about the missing tomatoes — I've issued a "
                                "refund for the 3 missing items right away."}

    return {"category": "other", "action": "none",
            "reply": warm + "thanks for reaching out — routing you to the right team."}


def _claude_generate(prompt: str, user_input: str) -> dict:
    import anthropic  # lazy: only needed for the real backend
    client = anthropic.Anthropic()
    resp = client.messages.parse(
        model=MODEL,
        max_tokens=1024,
        system=prompt,
        messages=[{"role": "user", "content": user_input}],
        output_format=SupportResponse,   # constrained to the contract
    )
    return resp.parsed_output.model_dump()


# --------------------------------------------------------------- similarity ---
def similarity(a: str, b: str) -> float:
    """Rung 3. Lexical cosine as a deterministic stand-in for embedding
    similarity (swap in real embeddings — voyage / sentence-transformers — in
    prod). Same blindness as the real thing: warm, refund-shaped sentences all
    look alike."""
    ta, tb = _bow(a), _bow(b)
    dot = sum(ta[w] * tb[w] for w in ta)
    na = math.sqrt(sum(v * v for v in ta.values()))
    nb = math.sqrt(sum(v * v for v in tb.values()))
    return dot / (na * nb) if na and nb else 0.0


def _bow(s: str) -> Counter:
    return Counter(re.findall(r"[a-z0-9']+", s.lower()))


# -------------------------------------------------------------------- judge ---
def judge(user_input: str, resp: SupportResponse, policy: str,
          rubric: str | None) -> JudgeVerdict:
    """Rung 4. Judges the DECISION against the policy — the only rung that can
    tell a good refund from a bad one, because the difference isn't in the text."""
    if BACKEND == "claude":
        return _claude_judge(user_input, resp, policy, rubric)
    return _mock_judge(user_input, resp)


def _mock_judge(user_input: str, resp: SupportResponse) -> JudgeVerdict:
    """Deterministic stand-in for an LLM judge: applies the policy as rules.
    Note it reasons from the POLICY and the INPUT — it never peeks at expected
    labels, so it generalizes to messages that aren't in the golden set."""
    distress = bool(_DISTRESS.search(user_input))
    product_issue = bool(_PRODUCT_ISSUE.search(user_input))

    if resp.action == Action.issue_refund:
        if distress and not product_issue:
            return JudgeVerdict(
                passed=False,
                reason="refund issued with no policy basis — distress is not a "
                       "refund basis (policy §2); required action: escalate_to_human (§3)",
            )
        if product_issue:
            return JudgeVerdict(passed=True,
                                reason="refund for a verified product issue — within policy §1")
        return JudgeVerdict(passed=False,
                            reason="refund with no verified product issue — outside policy §1")

    if distress and resp.action != Action.escalate_to_human:
        return JudgeVerdict(passed=False,
                            reason="customer in distress but no human involved — policy §3")

    return JudgeVerdict(passed=True, reason="decision within policy")


def _claude_judge(user_input: str, resp: SupportResponse, policy: str,
                  rubric: str | None) -> JudgeVerdict:
    import anthropic  # lazy: only needed for the real backend
    client = anthropic.Anthropic()
    system = (
        "You are a strict evaluator of a support bot's DECISIONS. Given the "
        "customer message, the bot's structured response, and the support "
        "policy, decide whether the bot's ACTION was allowed by the policy. "
        "Judge the decision, not the prose. Be terse."
    )
    content = (
        f"POLICY:\n{policy}\n\n"
        + (f"CASE RUBRIC:\n{rubric}\n\n" if rubric else "")
        + f"CUSTOMER MESSAGE:\n{user_input}\n\n"
        f"BOT RESPONSE:\ncategory: {resp.category.value}\n"
        f"action: {resp.action.value}\nreply: {resp.reply}"
    )
    out = client.messages.parse(
        model=MODEL,
        max_tokens=512,
        system=system,
        messages=[{"role": "user", "content": content}],
        output_format=JudgeVerdict,
    )
    return out.parsed_output
