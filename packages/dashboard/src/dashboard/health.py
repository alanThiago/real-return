import altair as alt
import pandas as pd
import streamlit as st

from dashboard.audit import (
    SOURCE_LABELS,
    daily_source_volume,
    format_audit_table,
    latest_runs_by_dag,
    recent_problems,
)


def render(runs: pd.DataFrame) -> None:
    st.title("Saúde dos dados")
    st.subheader("Últimas execuções por DAG")
    latest = latest_runs_by_dag(runs)
    if latest.empty:
        st.info("Ainda não há execuções registradas. O histórico está sendo carregado.")
    else:
        table = format_audit_table(latest, ["finished_at", "dag_id", "status", "rows_written"])
        st.table(table, hide_index=True)

    st.subheader("Volume por dia e fonte — últimos 7 dias")
    volume = daily_source_volume(runs)
    if not volume.empty:
        volume["source"] = volume["source"].replace(SOURCE_LABELS)
        st.altair_chart(
            alt.Chart(volume).mark_bar().encode(
                x=alt.X("day:T", title="Dia", axis=alt.Axis(format="%d/%m")),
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
        table = format_audit_table(
            problems, ["finished_at", "dag_id", "task_id", "status", "origin", "error_message"]
        )
        st.table(table, hide_index=True)
