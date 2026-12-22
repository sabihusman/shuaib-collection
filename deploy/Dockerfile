# The Shuaib Collection backend: upload page, pipeline, review pages.
# Build context is backend/ only (see compose.yaml), so private files can never enter the image.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Runtime dependencies: exact versions with sha256 hashes from backend/requirements.lock
# (made by deploy/lock.sh from pyproject.toml). Ready-built wheels only, so no package's
# setup script runs; a changed or tampered download fails the hash check.
COPY pyproject.toml requirements.lock ./
RUN pip install --require-hashes --only-binary :all: --no-deps -r requirements.lock \
 && pip check \
 && python -c "import importlib.metadata as m, re, tomllib; \
deps = tomllib.load(open('pyproject.toml', 'rb'))['project']['dependencies']; \
[m.version(re.split('[<>=!~; ]', d)[0]) for d in deps]"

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
