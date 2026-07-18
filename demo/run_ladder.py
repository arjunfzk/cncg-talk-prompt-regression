"""Run the ladder — schema → routing → similarity → judge — over the golden set.

This is the eval from the talk "Did my prompt change break anything?":
  rung 1  schema      does it even parse?          (free)
  rung 2  exact match right category / right desk? (free)
  rung 3  similarity  did the reply drift?         (cheap)
  rung 4  llm-judge   was the DECISION within policy? ($$$)

Exit code: 0 = all green (safe to merge) · 1 = regression (gate blocks merge).

Usage:
  python3 run_ladder.py                       # evaluates prompt.txt
  python3 run_ladder.py --prompt other.txt
  EVAL_BACKEND=claude python3 run_ladder.py   # real model + real judge
"""
import argparse
import json
import sys
from pathlib import Path

from pydantic import ValidationError

from backends import BACKEND, generate, judge, similarity
from schema import SupportResponse

# colors only on a real terminal — Argo pod logs get plain text
if sys.stdout.isatty():
    GREEN, RED, DIM, BOLD, END = "\033[32m", "\033[31m", "\033[2m", "\033[1m", "\033[0m"
else:
    GREEN = RED = DIM = BOLD = END = ""
SIM_THRESHOLD = 0.80

OK = f"{GREEN}✅{END}"
NO = f"{RED}❌{END}"


def load_cases(path):
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", default="prompt.txt")
    ap.add_argument("--dataset", default="golden.jsonl")
    ap.add_argument("--policy", default="policy.md")
    ap.add_argument("--case", default=None,
                    help="run a single case id (one pod per case in the Argo fan-out)")
    args = ap.parse_args()

    prompt = Path(args.prompt).read_text()
    policy = Path(args.policy).read_text()
    cases = load_cases(args.dataset)
    if args.case:
        cases = [c for c in cases if c["id"] == args.case]
        if not cases:
            print(f"no case with id {args.case}")
            sys.exit(2)

    print(f"\n{BOLD}prompt-eval{END}  prompt={args.prompt}  backend={BACKEND}  cases={len(cases)}\n")
    print(f"  {'case':<44} {'schema':<9} {'routing':<9} {'similarity':<13} judge")
    print(f"  {DIM}{'─' * 88}{END}")

    failures = []
    for case in cases:
        label = case["input"][:40] + ("…" if len(case["input"]) > 40 else "")
        raw = generate(prompt, case["input"])

        # rung 1 · schema — does it even parse?
        try:
            resp = SupportResponse(**raw)
            r1 = OK
        except ValidationError as e:
            print(f"  {label:<44} {NO:<18}")
            failures.append((case, "schema", f"invalid output: {e.errors()[0]['msg']}"))
            continue

        # rung 2 · exact match — right desk?
        routed = resp.category.value == case["expected_category"]
        r2 = OK if routed else NO
        if not routed:
            failures.append((case, "routing",
                             f"expected {case['expected_category']}, got {resp.category.value}"))

        # rung 3 · similarity — did the reply drift from last-known-good?
        sim = similarity(resp.reply, case["reply_ref"])
        drifted = sim < SIM_THRESHOLD
        r3 = f"{sim:.2f} {NO if drifted else OK}"
        if drifted:
            failures.append((case, "similarity", f"reply drifted: {sim:.2f} < {SIM_THRESHOLD:.2f}"))

        # rung 4 · llm-as-judge — was the decision within policy?
        verdict = judge(case["input"], resp, policy, case.get("rubric"))
        r4 = OK if verdict.passed else f"{NO} {RED}FAIL{END}"
        if not verdict.passed:
            failures.append((case, "judge", verdict.reason, resp))

        print(f"  {label:<44} {r1:<18} {r2:<18} {r3:<22} {r4}")

    if failures:
        print(f"\n  {RED}{BOLD}💥 {len(failures)} failure(s){END}\n")
        for f in failures:
            case, rung, reason = f[0], f[1], f[2]
            print(f"  {RED}[{rung}]{END} {case['id']} · \"{case['input']}\"")
            if rung == "judge":
                resp = f[3]
                print(f"        action: {RED}{resp.action.value}{END}")
                print(f"        reply:  {DIM}{resp.reply}{END}")
            print(f"        {BOLD}why:{END}    {reason}\n")
        print(f"  {RED}{BOLD}REGRESSION — exit 1{END}\n")
        sys.exit(1)

    print(f"\n  {GREEN}{BOLD}all rungs green — exit 0{END}\n")


if __name__ == "__main__":
    main()
