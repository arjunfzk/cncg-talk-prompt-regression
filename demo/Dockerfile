# The ladder eval, containerized — the working-tree prompt.txt (i.e. the change
# under review) is baked in next to the committed baseline, so the workflow can
# run either via a parameter without rebuilding.
FROM python:3.12-slim

WORKDIR /app

RUN pip install --no-cache-dir pydantic

COPY schema.py backends.py run_ladder.py policy.md golden.jsonl \
     prompt.txt prompt_baseline.txt ./

# exit code = the gate (0 pass / 1 regression)
ENTRYPOINT ["python3", "run_ladder.py"]
