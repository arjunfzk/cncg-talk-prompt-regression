"""Three-layer eval + gate for structured support triage.

Each case is checked by three independent layers, in order:
  1. schema   -- Pydantic validates the output contract (structured-output enforcement)
  2. category -- exact match on the routed category (deterministic)
  3. judge    -- an LLM-as-judge grades the reply's quality against a rubric

The exit code is the gate: 0 if every case passes all three, non-zero otherwise.
The whole point: a regression that slips past layers 1 and 2 (valid JSON, right
category, but a useless reply) is still caught by layer 3.

Usage:
  python3 eval/run_triage.py --prompt prompts/triage_v1_good.txt   # all pass
  python3 eval/run_triage.py --prompt prompts/triage_v2_terse.txt  # judge fails
  python3 eval/run_triage.py --prompt prompts/triage_v3_nojson.txt # schema fails
  EVAL_BACKEND=claude python3 eval/run_triage.py --prompt ...      # real Claude
"""
import argparse
import json
import sys
from pathlib import Path

from pydantic import ValidationError

from schema import TriageDecision
from backends import BACKEND, generate, judge


def load_cases(path):
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def evaluate_case(prompt, case):
    raw = generate(prompt, case["input"])

    # Layer 1 -- schema enforcement (Pydantic)
    try:
        decision = TriageDecision(**raw)
    except ValidationError as e:
        first = e.errors()[0]
        loc = ".".join(str(x) for x in first["loc"]) or "output"
        return "FAIL:schema", f"{loc}: {first['msg']}"

    # Layer 2 -- category correctness (deterministic)
    if decision.category.value != case["expected_category"]:
        return "FAIL:category", f"expected {case['expected_category']}, got {decision.category.value}"

    # Layer 3 -- reply quality (LLM-as-judge)
    verdict = judge(case["input"], decision.reply, case["rubric"])
    if not verdict.passed:
        return "FAIL:judge", f"score {verdict.score}/5 -- {verdict.reason}"

    return "PASS", f"cat={decision.category.value} judge={verdict.score}/5"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--dataset", default="eval/triage_dataset.jsonl")
    args = ap.parse_args()

    prompt = Path(args.prompt).read_text()
    cases = load_cases(args.dataset)

    print(f"backend={BACKEND}  prompt={Path(args.prompt).name}\n")
    failed = 0
    for case in cases:
        result, detail = evaluate_case(prompt, case)
        if result != "PASS":
            failed += 1
        print(f"[{result:<13}] {case['id']:<3} {detail}")

    total = len(cases)
    print(f"\n{total - failed}/{total} passed all layers")
    if failed:
        print("REGRESSION: gate failed")
        sys.exit(1)   # the gate
    print("OK")


if __name__ == "__main__":
    main()
