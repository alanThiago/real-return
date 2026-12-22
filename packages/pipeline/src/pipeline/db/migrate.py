from importlib.resources import files

from airflow.providers.postgres.hooks.postgres import PostgresHook
from psycopg import sql

from pipeline.db import REALRETURN_DB_CONNECTION_ID
from pipeline.settings import get_settings


def migrate() -> None:
    hook = PostgresHook(postgres_conn_id=REALRETURN_DB_CONNECTION_ID)
    migrations = files("pipeline.sql")
    for migration in sorted(migrations.iterdir(), key=lambda path: path.name):
        if migration.name.endswith(".sql"):
            with hook.get_conn() as connection, connection.cursor() as cursor:
                cursor.execute(migration.read_text(encoding="utf-8"))

    dashboard_role = sql.Identifier(get_settings().dashboard_db_user)
    with hook.get_conn() as connection, connection.cursor() as cursor:
        cursor.execute(sql.SQL("GRANT USAGE ON SCHEMA audit TO {} ").format(dashboard_role))
        cursor.execute(
            sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA audit TO {} ").format(
                dashboard_role
            )
        )
        cursor.execute(
            sql.SQL(
                "ALTER DEFAULT PRIVILEGES IN SCHEMA audit "
                "GRANT SELECT ON TABLES TO {}"
            ).format(dashboard_role)
        )


if __name__ == "__main__":
    migrate()
