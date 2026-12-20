FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.12 /uv /uvx /bin/
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1

WORKDIR /app

# Layers that change least come first, so a code change rebuilds only the last layers.

# dependencies (change only with uv.lock)
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-dev --no-install-project

# Chromium for private discovery (headless auto-explore) and for the sign-in window, which runs
# headed on a virtual screen (TigerVNC Xvnc) shown in the page through noVNC (websockify).
# Before `COPY src`: the browser is big and slow to download, and code changes must not download it again.
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 tigervnc-standalone-server novnc websockify \
  && /app/.venv/bin/playwright install --with-deps chromium \
  && rm -rf /var/lib/apt/lists/*

# do not run as root
RUN useradd --create-home --uid 10001 app \
  && mkdir /data && chown app /data

# the project code (changes often): only these layers rebuild after a code change
COPY src ./src
RUN uv sync --frozen --no-dev

USER app
# connected-account secrets (encrypted); mounted as a volume in Compose
ENV DATA_DIR=/data

ENV PATH="/app/.venv/bin:$PATH"
EXPOSE 8000 6080

HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health/live')" || exit 1

CMD ["uvicorn", "agentcatalog.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
