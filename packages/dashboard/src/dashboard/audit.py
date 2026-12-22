import re

import pandas as pd
from core.sources import BCB_USD_BRL, BINANCE_BTCUSDT

from dashboard.formatting import escape_table_text, format_datetime


SOURCE_LABELS = {
    BINANCE_BTCUSDT: "BTC (Binance)",
    BCB_USD_BRL: "Dólar (Banco Central)",
}
STATUS_LABELS = {"success": "sucesso", "retry": "nova tentativa", "failed": "falhou"}
ORIGIN_LABELS = {"api": "API", "sample": "amostra"}
AUDIT_HEADERS = {
    "finished_at": "Horário",
    "dag_id": "DAG",
    "task_id": "Tarefa",
    "status": "Status",
    "origin": "Origem",
    "rows_written": "Linhas gravadas",
    "error_message": "Problema",
}


def problem_summary(message: str) -> str:
    for source, label in SOURCE_LABELS.items():
        message = message.replace(source, label)
    rule, marker, _ = message.partition(": Test failed")
    if marker:
        return rule
    lines = message.splitlines()
    if not lines:
        return ""
    return re.split(
        r"(?:^\s*SELECT\b|\b(?:SQL\s*:|Query\s*:|Statement\s*:|SELECT\b.+\bFROM\b"
        r"|WITH\s+\w+\s+AS\s*\(|INSERT\s+INTO\b|UPDATE\s+\S+\s+SET\b"
        r"|DELETE\s+FROM\b))",
        lines[0],
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0].rstrip()[:200]


def format_audit_table(runs: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    table = runs.loc[:, columns].copy()
    table["finished_at"] = table["finished_at"].map(format_datetime)
    table["status"] = table["status"].replace(STATUS_LABELS)
    if "rows_written" in table:
        table["rows_written"] = table["rows_written"].astype("Int64")
    if "origin" in table:
        table["origin"] = table["origin"].replace(ORIGIN_LABELS)
    if "error_message" in table:
        table["error_message"] = table["error_message"].fillna("").map(problem_summary)
    return table.map(
        lambda value: escape_table_text(value) if isinstance(value, str) else value
    ).rename(columns=AUDIT_HEADERS)


def latest_runs_by_dag(runs: pd.DataFrame) -> pd.DataFrame:
    if runs.empty:
        return runs.copy()
    return (
        runs.sort_values("finished_at", ascending=False)
        .drop_duplicates("dag_id")
        .loc[:, ["dag_id", "status", "finished_at", "rows_written"]]
    )


def daily_source_volume(runs: pd.DataFrame) -> pd.DataFrame:
    if runs.empty:
        return pd.DataFrame(columns=["day", "source", "rows_written"])
    selected = runs.loc[runs["source"].notna() & runs["rows_written"].notna()].copy()
    selected["day"] = pd.to_datetime(selected["finished_at"]).dt.date
    return selected.groupby(["day", "source"], as_index=False)["rows_written"].sum()


def recent_problems(runs: pd.DataFrame) -> pd.DataFrame:
    if runs.empty:
        return runs.copy()
    return runs.loc[
        runs["status"].isin(["retry", "failed"]) | runs["origin"].eq("sample")
    ].copy()
