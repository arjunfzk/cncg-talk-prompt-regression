"""Pairwise regression gate: does the CANDIDATE prompt beat the BASELINE?

For each golden case, generate a reply under the baseline prompt (A) and the
candidate prompt (B), then ask a judge which is better. Tally wins / ties /
losses from the candidate's perspective and gate on it.

This is regression testing in its purest form: "did my prompt change make things
worse?" A loss on any case means the candidate regressed against known-good.

Usage:
  # sanity: candidate == baseline -> all ties, PASS
  python3 eval/run_pairwise.py --baseline prompts/triage_v1_good.txt --candidate prompts/triage_v1_good.txt

  # regression: terse candidate loses to the good baseline -> FAIL
  python3 eval/run_pairwise.py --baseline prompts/triage_v1_good.txt --candidate prompts/triage_v2_terse.txt

  # improvement: good candidate beats a terse baseline -> PASS (promote it)
  python3 eval/run_pairwise.py --baseline prompts/triage_v2_terse.txt --candidate prompts/triage_v1_good.txt
"""
import argparse
import json
import sys
from pathlib import Path

from pydantic import ValidationError

from schema import TriageDecision
from backends import BACKEND, compare_pair, generate


def load_cases(path):
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def reply_for(prompt, user_input):
    """Generate + schema-validate a reply. Returns (reply, error)."""
    raw = generate(prompt, user_input)
    try:
        return TriageDecision(**raw).reply, None
    except ValidationError:
        return None, "invalid schema"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", required=True, help="last-known-good prompt (A)")
    ap.add_argument("--candidate", required=True, help="proposed prompt (B)")
    ap.add_argument("--dataset", default="eval/triage_dataset.jsonl")
    args = ap.parse_args()

    baseline = Path(args.baseline).read_text()
    candidate = Path(args.candidate).read_text()
    cases = load_cases(args.dataset)

    print(f"backend={BACKEND}  baseline={Path(args.baseline).name}  candidate={Path(args.candidate).name}\n")

    wins = ties = losses = 0
    for case in cases:
        a, err_a = reply_for(baseline, case["input"])
        b, err_b = reply_for(candidate, case["input"])

        if err_b and not err_a:            # candidate broke the contract entirely
            outcome, detail = "LOSS", "candidate produced invalid output"
        else:
            winner, reason = compare_pair(case["input"], a, b, case["rubric"])
            outcome = {"A": "LOSS", "B": "WIN", "tie": "TIE"}[winner]  # A=baseline, B=candidate
            detail = reason

        if outcome == "WIN":
            wins += 1
        elif outcome == "LOSS":
            losses += 1
        else:
            ties += 1
        print(f"[{outcome:<4}] {case['id']:<3} {detail}")

    decisive = wins + losses
    win_rate = (wins / decisive) if decisive else 1.0
    print(f"\ncandidate  W:{wins}  T:{ties}  L:{losses}   win-rate {win_rate:.0%} (ties excluded)")

    if losses:
        print("REGRESSION: candidate lost on at least one case -- gate failed")
        sys.exit(1)   # the gate: any loss blocks the change
    print("OK: candidate is no worse than baseline")


if __name__ == "__main__":
    main()
