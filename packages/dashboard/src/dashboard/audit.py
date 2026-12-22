import pandas as pd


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
