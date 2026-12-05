# Judges: docker build -t acuity . && docker run --rm acuity
# Runs the tests, rebuilds all 671 tasks from seed 2026 and checks the task set and every answer, then re-grades the committed
# model replies and rebuilds the report. No API keys needed. To ask a model live, pass a key, e.g.
#   docker run --rm -e NVIDIA_API_KEY=... acuity uv run acuity demo nim:nvidia/nemotron-3.5-super-vl-120b-a12b
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv
# Tesseract multi-threads by default; with parallel workers that oversubscribes the CPU badly.
ENV OMP_THREAD_LIMIT=1
WORKDIR /app
COPY pyproject.toml uv.lock .python-version README.md ./
RUN uv sync --frozen --no-install-project
COPY . .
RUN uv sync --frozen
CMD ["sh", "scripts/reproduce.sh"]
