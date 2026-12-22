import altair as alt
import pandas as pd
import streamlit as st

from dashboard.audit import daily_source_volume, latest_runs_by_dag, recent_problems
from dashboard.formatting import format_datetime


def render(runs: pd.DataFrame) -> None:
    st.title("Saúde dos dados")
    st.subheader("Últimas execuções por DAG")
    latest = latest_runs_by_dag(runs)
    if latest.empty:
        st.info("Ainda não há execuções registradas. O histórico está sendo carregado.")
    else:
        table = latest.copy()
        table["finished_at"] = table["finished_at"].map(format_datetime)
        st.table(table, hide_index=True)

    st.subheader("Volume por dia e fonte — últimos 7 dias")
    volume = daily_source_volume(runs)
    if not volume.empty:
        st.altair_chart(
            alt.Chart(volume).mark_bar().encode(
                x=alt.X("day:T", title="Dia"),
                y=alt.Y("rows_written:Q", title="Linhas gravadas"),
                color=alt.Color("source:N", title="Fonte"),
                xOffset="source:N",
            ),
            width="stretch",
        )
    else:
        st.write("Sem volume registrado no período.")

    st.subheader("Problemas dos últimos 7 dias")
    problems = recent_problems(runs)
    if problems.empty:
        st.success("Nenhum problema registrado nos últimos 7 dias.")
    else:
        table = problems[["finished_at", "dag_id", "task_id", "status", "origin", "error_message"]].copy()
        table["finished_at"] = table["finished_at"].map(format_datetime)
        st.table(table, hide_index=True)
