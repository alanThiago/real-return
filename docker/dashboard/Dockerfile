FROM ghcr.io/astral-sh/uv:0.13.7 AS uv

FROM python:3.13-slim

COPY --from=uv /uv /uvx /bin/

WORKDIR /build
COPY pyproject.toml uv.lock ./
COPY packages/core/pyproject.toml packages/core/pyproject.toml
COPY packages/pipeline/pyproject.toml packages/pipeline/pyproject.toml
COPY packages/dashboard/pyproject.toml packages/dashboard/pyproject.toml

RUN uv export --frozen --package dashboard --no-dev --no-hashes \
        --no-emit-workspace --output-file /tmp/dashboard-requirements.txt \
    && uv pip install --system --requirement /tmp/dashboard-requirements.txt

COPY packages/core packages/core
COPY packages/dashboard packages/dashboard

RUN uv pip install --system --no-deps packages/core packages/dashboard

RUN useradd --create-home --shell /usr/sbin/nologin dashboard

WORKDIR /app

USER dashboard

CMD ["streamlit", "run", "/build/packages/dashboard/src/dashboard/app.py", "--server.address=0.0.0.0", "--server.port=8501"]

