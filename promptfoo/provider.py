"""A promptfoo custom provider that reuses our deterministic mock LLM.

promptfoo calls `call_api` for each test case. We keep the exact same mock so
the promptfoo run is offline and reproducible -- and catches the same t3/t7
regression as our own run_eval.py. Swap this for promptfoo's built-in
`anthropic:` / `openai:` providers to hit a real model.
"""
import os
import sys

# make eval/mock_llm.py importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "eval"))
from mock_llm import generate  # noqa: E402


def call_api(prompt, options, context):
    # PROMPT_FILE selects which prompt version we're testing (v1 good / v2 broken).
    prompt_file = os.environ.get(
        "PROMPT_FILE",
        os.path.join(os.path.dirname(__file__), "..", "prompts", "v1_good.txt"),
    )
    instructions = open(prompt_file).read()
    ticket = prompt  # promptfoo renders our "{{input}}" template down to the ticket text
    category = generate(instructions, ticket)
    return {"output": category}
