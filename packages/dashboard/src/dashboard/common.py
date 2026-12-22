from datetime import datetime

import pandas as pd
import streamlit as st

from dashboard.formatting import format_age, format_date, format_datetime
from dashboard.freshness import btc_freshness, usd_freshness


def render_freshness(references: pd.DataFrame, now: datetime) -> None:
    if references.empty:
        last_open = last_quote = None
    else:
        row = references.iloc[0]
        last_open = row.get("last_open_time")
        last_quote = row.get("last_usd_brl_quote_date")
    btc = btc_freshness(last_open, now)
    usd = usd_freshness(last_quote, now)
    btc_reference = "sem referência" if btc.reference is None else format_datetime(btc.reference)
    usd_reference = "sem referência" if usd.reference is None else format_date(usd.reference)
    left, right = st.columns(2)
    left.metric("Atualidade do BTC", btc.state, f"referência {btc_reference} · {format_age(btc.age)}")
    right.metric("Atualidade do dólar", usd.state, f"referência {usd_reference} · {format_age(usd.age)}")


def render_sample_warning(origins: pd.DataFrame) -> None:
    sample = origins.loc[origins["origin"].eq("sample")] if not origins.empty else origins
    if sample.empty:
        return
    start = pd.to_datetime(sample["period_start"].min()).to_pydatetime()
    end = pd.to_datetime(sample["period_end"].max()).to_pydatetime()
    st.warning(
        "Parte dos dados exibidos vem do retrato de amostra "
        f"({format_datetime(start)} a {format_datetime(end)})."
    )
