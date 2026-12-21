# The Shuaib Collection backend: upload page, pipeline, review pages.
# Build context is backend/ only (see compose.yaml), so private files can never enter the image.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Runtime dependencies straight from pyproject.toml (dev tools are not installed).
COPY pyproject.toml ./
RUN python -c "import tomllib; print('\n'.join(tomllib.load(open('pyproject.toml','rb'))['project']['dependencies']))" > /tmp/requirements.txt \
 && pip install -r /tmp/requirements.txt \
 && rm /tmp/requirements.txt

# Source only: no tests, no caches.
COPY api ./api
COPY assess ./assess
COPY pipeline ./pipeline
COPY shop ./shop
RUN find /app -name __pycache__ -prune -exec rm -rf {} + \
 && useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin app

USER 10001
EXPOSE 8000

# One worker: the upload rate limit lives in memory.
CMD ["python", "-m", "uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
