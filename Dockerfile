FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app/src

RUN pip install --no-cache-dir uv

COPY pyproject.toml uv.lock README.md ./

RUN uv sync --frozen --extra oci --no-dev

ENV PATH="/app/.venv/bin:$PATH"

COPY src ./src

CMD ["fdk", "/app/src/entrypoints/providers/oci_function.py", "handler"]
