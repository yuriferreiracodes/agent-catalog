FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.12 /uv /uvx /bin/
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1

WORKDIR /app

# dependencies first, for layer cache
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-dev --no-install-project

COPY src ./src
RUN uv sync --frozen --no-dev

# headless Chromium for private discovery (auto-explore with the connected session)
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 \
  && /app/.venv/bin/playwright install --with-deps --only-shell chromium \
  && rm -rf /var/lib/apt/lists/*

# do not run as root
RUN useradd --create-home --uid 10001 app \
  && mkdir /data && chown app /data
USER app
# connected-account secrets (encrypted); mounted as a volume in Compose
ENV DATA_DIR=/data

ENV PATH="/app/.venv/bin:$PATH"
EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health/live')" || exit 1

CMD ["uvicorn", "agentcatalog.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
