# Did My Prompt Change Break Anything?

Golden-dataset LLM regression testing on Kubernetes with **Argo Workflows**.

A prompt change fans out across a golden dataset as parallel pods; any regressed
case exits non-zero, turns its node red, and fails the workflow — a merge-blocking
quality gate for LLM behavior.

```
prompt change ──> Argo Workflow ──> fan-out: one pod per test case ──> gate (pass/fail)
```

## Layout

| Path | What |
|------|------|
| `eval/dataset.jsonl` | The golden dataset: support tickets + expected category |
| `eval/mock_llm.py`   | Deterministic stand-in for an LLM (swap for a real client) |
| `eval/run_eval.py`   | Scorer + gate: exits non-zero on regression |
| `prompts/v1_good.txt`| Healthy prompt (all cases pass) |
| `prompts/v2_broken.txt`| "Simplified" prompt that silently drops the `feature` category |
| `Dockerfile`         | Packages the eval into an image |
| `job.yaml`           | Run the eval as a plain Kubernetes Job (the gate, no Argo) |
| `argo/eval-workflow.yaml` | The Argo Workflow: fan-out over the dataset + gate |

## Prerequisites

Docker, plus:
```bash
# kubectl + kind (installed to ~/.local/bin here)
# argo CLI + argo controller (installed into the cluster)
```

## Run it

```bash
export PATH="$HOME/.local/bin:$PATH"

# 0) eval locally, no infra
python3 eval/run_eval.py --prompt prompts/v1_good.txt   --dataset eval/dataset.jsonl   # 8/8, exit 0
python3 eval/run_eval.py --prompt prompts/v2_broken.txt --dataset eval/dataset.jsonl   # 6/8, exit 1

# 1) build + load image into the kind cluster
docker build -t prompt-eval:demo .
kind load docker-image prompt-eval:demo --name promptci

# 2) plain Kubernetes Job
kubectl apply -f job.yaml

# 3) Argo Workflow — GOOD prompt (all green)
argo submit -n argo argo/eval-workflow.yaml --watch

# 4) Argo Workflow — BROKEN prompt (t3, t7 red, workflow Failed)
argo submit -n argo argo/eval-workflow.yaml -p prompt=prompts/v2_broken.txt --watch
```

## Web UI

```bash
kubectl -n argo port-forward deploy/argo-server 2746:2746
# open https://localhost:2746  (self-signed cert; click through the warning)
```

## Gotchas worth knowing (and mentioning on stage)

- **Local images need `kind load`** and `imagePullPolicy: IfNotPresent`, else `ImagePullBackOff`.
- **Install Argo with `kubectl apply --server-side`** — the CRDs exceed the 256 KB client-side annotation limit.
- **Set `command:` explicitly in Argo containers** — the emissary executor won't infer a local image's `ENTRYPOINT` and will try (and fail) to pull metadata from a registry.
- **`backoffLimit: 0` / no retries** — a prompt regression is not a flaky test; fail once.

## Production swaps

- Replace `mock_llm.generate()` with a real Anthropic/OpenAI call at temperature 0.
- Or drop **promptfoo** into the eval container — Argo is the substrate, the eval tool is pluggable.
- Trigger automatically on a prompt-file change with **Argo Events** (webhook → sensor → workflow).
- At scale, add **Kueue** for per-team quotas and priority scheduling of eval jobs.
