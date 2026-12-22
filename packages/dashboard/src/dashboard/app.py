from datetime import datetime, timedelta, timezone

import psycopg
import streamlit as st

from dashboard import queries
from dashboard.common import render_freshness, render_sample_warning
from dashboard.health import render as render_health
from dashboard.investor import render as render_investor
from dashboard.settings import get_settings


settings = get_settings()
st.set_page_config(page_title="Real Return", page_icon="₿", layout="wide")
page = st.sidebar.radio("Página", ["Investidor", "Saúde dos dados"])


@st.fragment(run_every=timedelta(seconds=settings.dashboard_refresh_seconds))
def content() -> None:
    now = datetime.now(timezone.utc)
    period = st.selectbox("Período", [7, 30, 90], index=0, format_func=lambda days: f"{days} dias")
    start = now - timedelta(days=period)
    try:
        references = queries.latest_references()
        origins = queries.displayed_origins(start, now)
        render_freshness(references, now)
        render_sample_warning(origins)
        if page == "Investidor":
            render_investor(
                queries.hourly_metrics(start, now),
                queries.daily_returns(start.date(), now.date()),
                queries.latest_alerts(),
            )
        else:
            render_health(queries.audit_summary(now - timedelta(days=7)))
    except psycopg.Error:
        st.title("Real Return")
        st.info("O histórico está sendo carregado. Os dados aparecerão aqui em alguns minutos.")


content()

