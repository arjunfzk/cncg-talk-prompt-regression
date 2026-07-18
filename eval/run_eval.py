"""Run the golden-dataset eval and turn the result into an exit code.

The exit code IS the gate: 0 = passed, non-zero = regression. Later, Argo
reads that exit code -- a failed process becomes a red node in the workflow.

Usage:
  # whole dataset (Step 1, local):
  python3 eval/run_eval.py --prompt prompts/v1_good.txt --dataset eval/dataset.jsonl

  # a single case by id (Step 6, one case per Argo pod):
  python3 eval/run_eval.py --prompt prompts/v1_good.txt --dataset eval/dataset.jsonl --case-id t3
"""

import argparse
import json
import sys
from pathlib import Path

from mock_llm import generate


def normalize(s):
    return s.strip().lower()


def score(prediction, expected):
    """Exact-match scorer. Swap this for embedding similarity or an
    LLM-as-judge and NOTHING else in the pipeline has to change."""
    return 1.0 if normalize(prediction) == normalize(expected) else 0.0


def load_cases(path):
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def run_case(prompt, case):
    prediction = generate(prompt, case["input"])
    return {
        "id": case["id"],
        "expected": case["expected"],
        "prediction": prediction,
        "score": score(prediction, case["expected"]),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--case-id", help="run only this case (used by Argo fan-out)")
    ap.add_argument("--threshold", type=float, default=1.0,
                    help="minimum accuracy to pass (default 1.0 = no regressions allowed)")
    args = ap.parse_args()

    prompt = Path(args.prompt).read_text()
    cases = load_cases(args.dataset)
    if args.case_id:
        cases = [c for c in cases if c["id"] == args.case_id]
        if not cases:
            sys.exit(f"no case with id {args.case_id!r}")

    results = [run_case(prompt, c) for c in cases]
    for r in results:
        mark = "PASS" if r["score"] == 1.0 else "FAIL"
        print(f"[{mark}] {r['id']:<3} expected={r['expected']:<8} got={r['prediction']}")

    passed = sum(r["score"] for r in results)
    total = len(results)
    accuracy = passed / total
    print(f"\naccuracy {passed:.0f}/{total} = {accuracy:.0%}  (threshold {args.threshold:.0%})")

    if accuracy < args.threshold:
        print("REGRESSION: below threshold")
        sys.exit(1)  # <-- the gate
    print("OK")


if __name__ == "__main__":
    main()
