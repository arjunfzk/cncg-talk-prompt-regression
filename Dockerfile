# A small, reproducible image that contains the eval, the dataset, and both prompts.
FROM python:3.12-slim

WORKDIR /app

# Copy the eval code and the data it needs. No pip install: the eval uses only
# the Python standard library, so the image stays tiny and builds in seconds.
COPY eval/ ./eval/
COPY prompts/ ./prompts/

# ENTRYPOINT is the command that always runs; CMD is the default arguments,
# which you can override at run time (that's how Argo will pass one case per pod).
# The script's exit code becomes the container's exit code -- the gate survives.
ENTRYPOINT ["python3", "eval/run_eval.py"]
CMD ["--prompt", "prompts/v1_good.txt", "--dataset", "eval/dataset.jsonl"]
