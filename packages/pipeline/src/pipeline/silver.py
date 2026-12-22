from datetime import datetime
from importlib.resources import files
from typing import Any

from airflow.providers.postgres.hooks.postgres import PostgresHook

from pipeline.db import REALRETURN_DB_CONNECTION_ID


def loaded_range(written_windows: list[dict[str, str]]) -> dict[str, str | None]:
    if not written_windows:
        return {"start": None, "end": None, "origin": None}
    return {
        "start": written_windows[0]["start"],
        "end": written_windows[-1]["end"],
        "origin": written_windows[0]["origin"],
    }


def load_from_bronze(
    sql_file: str,
    source: str,
    written_windows: list[dict[str, str]],
    execution_window_end: str,
    bind_parameters: dict[str, Any],
) -> dict[str, int]:
    if not written_windows:
        return {"rows_read": 0, "rows_rejected": 0, "rows_written": 0}

    statement = files("pipeline.sql.silver").joinpath(sql_file).read_text(
        encoding="utf-8"
    )
    parameters = {
        "source": source,
        "window_starts": [
            datetime.fromisoformat(window["start"])
            for window in written_windows
        ],
        "window_end": datetime.fromisoformat(execution_window_end),
        **bind_parameters,
    }
    hook = PostgresHook(postgres_conn_id=REALRETURN_DB_CONNECTION_ID)
    with hook.get_conn() as connection, connection.cursor() as cursor:
        cursor.execute(statement, parameters)
        rows_read, rows_rejected, rows_written = cursor.fetchone()
    return {
        "rows_read": rows_read,
        "rows_rejected": rows_rejected,
        "rows_written": rows_written,
    }
