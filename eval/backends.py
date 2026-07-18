"""Two swappable backends for BOTH the generator and the judge.

    EVAL_BACKEND=mock   (default) -- deterministic, offline, free. Use for the
                                     recording and for CI reliability.
    EVAL_BACKEND=claude           -- real Claude via messages.parse(). Set an
                                     API key (ANTHROPIC_API_KEY or `ant auth login`)
                                     and `pip install anthropic`.

The point of the talk: the eval *methodology* is identical either way. The mock
just stands in for the model so the pipeline is reproducible on stage.
"""
import os

from schema import JudgeVerdict, PairwiseVerdict, TriageDecision
from mock_llm import _allowed_categories, _latent_category  # reuse the keyword classifier

BACKEND = os.environ.get("EVAL_BACKEND", "mock")
MODEL = "claude-opus-4-8"


# ---------------------------------------------------------------- generator ---
def generate(prompt: str, user_input: str) -> dict:
    """Run the system-under-test on one ticket; return a raw dict to be validated."""
    return _claude_generate(prompt, user_input) if BACKEND == "claude" else _mock_generate(prompt, user_input)


_HELPFUL = {
    "billing": "Thanks for flagging this billing issue -- I've opened an investigation and we'll correct any error and follow up within 3-5 business days.",
    "bug": "Thanks for the report -- I've logged this bug for engineering and will update you as soon as we have a fix or a workaround.",
    "feature": "Great suggestion -- I've passed this feature request to our product team and added your vote; we'll share roadmap updates.",
    "account": "You can reset your password via the 'Forgot password' link on the sign-in page; if that doesn't work, reply here and I'll restore access.",
    "other": "Thanks for reaching out -- I've routed your message to the right team and we'll follow up shortly with next steps.",
}


def _mock_generate(prompt: str, user_input: str) -> dict:
    allowed = _allowed_categories(prompt)
    category = _latent_category(user_input)
    if category not in allowed:            # taxonomy regression -> layer 1 catches
        category = "other"

    if "output: json" not in prompt.lower():
        # The prompt dropped its output-format instruction: the "model" replies in
        # prose instead of structured JSON. Missing fields -> Pydantic ValidationError.
        return {"text": f"This looks like a {category} issue; someone will follow up."}

    if "terse" in prompt.lower():
        reply = "Please contact support."   # valid JSON, right category, but useless -> layer 3 catches
    else:
        reply = _HELPFUL.get(category, _HELPFUL["other"])

    priority = "high" if category in ("billing", "bug") else "medium"
    return {"category": category, "priority": priority, "reply": reply}


def _claude_generate(prompt: str, user_input: str) -> dict:
    import anthropic  # lazy: only needed for the real backend
    client = anthropic.Anthropic()
    resp = client.messages.parse(
        model=MODEL,
        max_tokens=1024,
        system=prompt,
        messages=[{"role": "user", "content": user_input}],
        output_format=TriageDecision,   # Claude is constrained to this schema
    )
    return resp.parsed_output.model_dump()


# -------------------------------------------------------------------- judge ---
def judge(user_input: str, reply: str, rubric: str) -> JudgeVerdict:
    """Grade one reply against its rubric."""
    return _claude_judge(user_input, reply, rubric) if BACKEND == "claude" else _mock_judge(user_input, reply, rubric)


_GENERIC = {"please contact support.", "contact support.", "we'll get back to you.", "thanks for reaching out."}


def _mock_judge(user_input: str, reply: str, rubric: str) -> JudgeVerdict:
    """A deterministic stand-in for an LLM judge: rewards specific, actionable replies."""
    r = reply.strip().lower()
    specific = len(reply.strip()) >= 40 and r not in _GENERIC and not r.startswith("please contact")
    score = 5 if specific else 2
    reason = (
        "addresses the specific issue with a concrete next step"
        if specific
        else "generic deflection; does not address the issue or give a next step"
    )
    return JudgeVerdict(score=score, passed=score >= 3, reason=reason)


def _claude_judge(user_input: str, reply: str, rubric: str) -> JudgeVerdict:
    import anthropic  # lazy: only needed for the real backend
    client = anthropic.Anthropic()
    system = (
        "You are a strict evaluator of customer-support replies. Given the customer "
        "message, the agent's reply, and a rubric, score the reply 1-5 and decide "
        "pass/fail. Pass only if the reply genuinely satisfies the rubric. Be terse."
    )
    content = f"CUSTOMER MESSAGE:\n{user_input}\n\nAGENT REPLY:\n{reply}\n\nRUBRIC:\n{rubric}"
    resp = client.messages.parse(
        model=MODEL,
        max_tokens=512,
        system=system,
        messages=[{"role": "user", "content": content}],
        output_format=JudgeVerdict,
    )
    return resp.parsed_output


# ----------------------------------------------------------- pairwise judge ---
_SWAP = {"A": "B", "B": "A", "tie": "tie"}


def compare_pair(user_input: str, reply_a: str, reply_b: str, rubric: str):
    """Return ('A'|'B'|'tie', reason) for which reply is better.

    Judged BOTH orders and reconciled: if flipping A/B flips the winner, the
    judge is position-biased on this case, so we call it a tie. This is the
    standard debias trick for pairwise LLM judging.
    """
    v1 = _compare_once(user_input, reply_a, reply_b, rubric)          # A=reply_a
    v2 = _compare_once(user_input, reply_b, reply_a, rubric)          # A=reply_b (swapped)
    v2_in_original_labels = _SWAP[v2.winner.value]
    if v1.winner.value == v2_in_original_labels:
        return v1.winner.value, v1.reason
    return "tie", "order-swap disagreed -> tie (position bias)"


def _compare_once(user_input, a, b, rubric) -> PairwiseVerdict:
    return _claude_compare(user_input, a, b, rubric) if BACKEND == "claude" else _mock_compare(a, b)


def _quality(reply: str) -> int:
    """Same specificity heuristic the mock judge uses, as a 2-or-5 proxy score."""
    r = reply.strip().lower()
    specific = len(reply.strip()) >= 40 and r not in _GENERIC and not r.startswith("please contact")
    return 5 if specific else 2


def _mock_compare(a: str, b: str) -> PairwiseVerdict:
    qa, qb = _quality(a), _quality(b)
    winner = "A" if qa > qb else "B" if qb > qa else "tie"
    return PairwiseVerdict(winner=winner, reason=f"A={qa}/5 vs B={qb}/5")


def _claude_compare(user_input: str, a: str, b: str, rubric: str) -> PairwiseVerdict:
    import anthropic  # lazy: only needed for the real backend
    client = anthropic.Anthropic()
    system = (
        "You compare two customer-support replies (A and B) to the same message "
        "against a rubric, and decide which is better. Answer A, B, or tie. Be terse."
    )
    content = f"CUSTOMER MESSAGE:\n{user_input}\n\nREPLY A:\n{a}\n\nREPLY B:\n{b}\n\nRUBRIC:\n{rubric}"
    resp = client.messages.parse(
        model=MODEL,
        max_tokens=512,
        system=system,
        messages=[{"role": "user", "content": content}],
        output_format=PairwiseVerdict,
    )
    return resp.parsed_output
