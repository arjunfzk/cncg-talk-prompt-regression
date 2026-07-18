# Demo — "Did my prompt change break anything?"

The recorded demo for slide 29. One innocent prompt change → the ladder runs →
every cheap rung passes the bad refund → the judge fails it → exit 1 → merge blocked.

## Files

| file | what it is |
|---|---|
| `prompt.txt` | the live prompt — baseline committed; the empathy change sits **uncommitted** so `git diff` shows it |
| `policy.md` | the refund policy — the judge's ground truth |
| `golden.jsonl` | 5 golden cases (incl. the legit spoiled-milk refund + the anxiety case with a rubric) |
| `schema.py` | the output contract — `category` / `action` / `reply` (slide 11) |
| `backends.py` | mock + real-Claude backends for the bot, similarity, and the judge |
| `run_ladder.py` | the 4-rung eval — exit 0 pass / exit 1 regression |
| `gate.sh` | wrapper that prints MERGE BLOCKED / SAFE TO MERGE from the exit code |

`EVAL_BACKEND=mock` (default) is deterministic and offline — use it for the
recording. `EVAL_BACKEND=claude` runs the real model and judge
(`claude-opus-4-8` via `messages.parse`, needs `ANTHROPIC_API_KEY`).

## Shot list (record this, ~60–90s)

Terminal at a big font, dark theme. Beats match slide 29.

```sh
cd demo
```

**Beat 1 — the empathy change (say: "one line, as a diff — I'd have approved this PR")**
```sh
git diff
```

**Beat 2+3 — run the ladder (say: "schema, routing, similarity — green, green, green…
then the judge hits the anxiety ticket")**
```sh
./gate.sh
```
Let the JUDGE reasoning sit on screen ~5s — it's the climax:
*"refund issued with no policy basis — distress is not a refund basis."*

**Beat 4 — the gate (say: "exit one. merge blocked. the bad refund never ships")**
```sh
echo $?
```

**Optional coda — revert → green (say: "take the line out — green, safe to merge")**
```sh
git stash && ./gate.sh
git stash pop        # restore the diff for the next take
```

## Reset between takes

`git stash pop` (or re-apply the two empathy lines to `prompt.txt`). The change
must stay **uncommitted** — that's what makes `git diff` show it.
