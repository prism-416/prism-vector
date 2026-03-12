FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app

# uv for dependency resolution and install
RUN pip install --no-cache-dir uv

# Install dependencies from pyproject (OCI adapter included by default)
COPY pyproject.toml README.md ./
RUN uv export --no-dev --extra oci --format requirements-txt > /tmp/requirements.txt \
    && uv pip install --system --no-cache-dir -r /tmp/requirements.txt

# Application source
COPY src ./src

# Default container command for OCI Functions Python FDK.
# For other providers, override CMD at deploy/runtime level.
CMD ["fdk", "/app/src/entrypoints/providers/oci_function.py", "handler"]
