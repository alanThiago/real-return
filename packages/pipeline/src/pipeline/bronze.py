from datetime import datetime
from typing import Any

from airflow.providers.postgres.hooks.postgres import PostgresHook
from psycopg.types.json import Jsonb

from core.tables import BRONZE_API_RESPONSES
from pipeline.db import REALRETURN_DB_CONNECTION_ID


def write_bronze(
    source: str,
    window: dict[str, str],
    payload: Any,
    origin: str,
    run_id: str,
) -> None:
    hook = PostgresHook(postgres_conn_id=REALRETURN_DB_CONNECTION_ID)
    statement = f"""
        INSERT INTO {BRONZE_API_RESPONSES}
            (source, window_start, window_end, payload, origin, run_id, ingested_at)
        VALUES (%s, %s, %s, %s, %s, %s, now())
        ON CONFLICT (source, window_start) DO UPDATE SET
            window_end = EXCLUDED.window_end,
            payload = EXCLUDED.payload,
            origin = EXCLUDED.origin,
            run_id = EXCLUDED.run_id,
            ingested_at = EXCLUDED.ingested_at
    """
    hook.run(
        statement,
        parameters=(
            source,
            datetime.fromisoformat(window["start"]),
            datetime.fromisoformat(window["end"]),
            Jsonb(payload),
            origin,
            run_id,
        ),
    )


def read_bronze(source: str, window_starts: list[str]) -> list[Any]:
    if not window_starts:
        return []
    hook = PostgresHook(postgres_conn_id=REALRETURN_DB_CONNECTION_ID)
    records = hook.get_records(
        f"""
            SELECT payload
            FROM {BRONZE_API_RESPONSES}
            WHERE source = %s AND window_start = ANY(%s::timestamptz[])
            ORDER BY window_start
        """,
        parameters=(source, window_starts),
    )
    return [record[0] for record in records]
