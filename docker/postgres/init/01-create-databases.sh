#!/usr/bin/env bash
set -euo pipefail

psql --set ON_ERROR_STOP=1 \
    --username "$POSTGRES_USER" \
    --dbname postgres \
    --set airflow_database="$AIRFLOW_DB_NAME" \
    --set airflow_user="$AIRFLOW_DB_USER" \
    --set airflow_password="$AIRFLOW_DB_PASSWORD" \
    --set project_database="$REALRETURN_DB_NAME" \
    --set pipeline_user="$PIPELINE_DB_USER" \
    --set pipeline_password="$PIPELINE_DB_PASSWORD" \
    --set dashboard_user="$DASHBOARD_DB_USER" \
    --set dashboard_password="$DASHBOARD_DB_PASSWORD" <<'SQL'
SELECT format('CREATE ROLE %I LOGIN PASSWORD %L', :'airflow_user', :'airflow_password')
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = :'airflow_user') \gexec

SELECT format('CREATE ROLE %I LOGIN PASSWORD %L', :'pipeline_user', :'pipeline_password')
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = :'pipeline_user') \gexec

SELECT format('CREATE ROLE %I LOGIN PASSWORD %L', :'dashboard_user', :'dashboard_password')
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = :'dashboard_user') \gexec

SELECT format('CREATE DATABASE %I OWNER %I', :'airflow_database', :'airflow_user')
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = :'airflow_database') \gexec

SELECT format('CREATE DATABASE %I OWNER %I', :'project_database', :'pipeline_user')
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = :'project_database') \gexec

SELECT format('REVOKE CONNECT, TEMPORARY ON DATABASE %I FROM PUBLIC', :'airflow_database') \gexec
SELECT format('REVOKE CONNECT, TEMPORARY ON DATABASE %I FROM PUBLIC', :'project_database') \gexec

SELECT format('GRANT CONNECT ON DATABASE %I TO %I', :'airflow_database', :'airflow_user') \gexec
SELECT format('GRANT CONNECT ON DATABASE %I TO %I', :'project_database', :'pipeline_user') \gexec
SELECT format('GRANT CONNECT ON DATABASE %I TO %I', :'project_database', :'dashboard_user') \gexec
SQL

