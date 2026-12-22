FROM ghcr.io/astral-sh/uv:0.13.7 AS uv

FROM apache/airflow:3.4.1-python3.13

COPY --from=uv /uv /uvx /bin/

USER root

WORKDIR /build
COPY pyproject.toml uv.lock ./
COPY packages/core/pyproject.toml packages/core/pyproject.toml
COPY packages/pipeline/pyproject.toml packages/pipeline/pyproject.toml
COPY packages/dashboard/pyproject.toml packages/dashboard/pyproject.toml

RUN uv export --frozen --package pipeline --no-dev --no-hashes \
        --no-emit-workspace --output-file /tmp/pipeline-requirements.txt \
    && uv pip install --python /home/airflow/.local/bin/python \
        --requirement /tmp/pipeline-requirements.txt

COPY packages/core packages/core
COPY packages/pipeline packages/pipeline

RUN uv pip install --python /home/airflow/.local/bin/python \
        --no-deps packages/core packages/pipeline

COPY --chown=airflow:0 packages/pipeline/src/pipeline/dags /opt/airflow/dags

USER airflow

WORKDIR /opt/airflow

