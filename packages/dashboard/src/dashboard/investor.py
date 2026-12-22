import altair as alt
import pandas as pd
import streamlit as st

from dashboard.formatting import (
    SAO_PAULO,
    escape_table_text,
    format_brl,
    format_date,
    format_datetime,
    format_percent,
    format_usd,
)
from dashboard.returns import return_effects


ALERT_NAMES = {
    "rsi_overbought": "RSI sobrecomprado",
    "rsi_oversold": "RSI sobrevendido",
    "bb_upper_break": "Rompimento da banda superior",
    "bb_lower_break": "Rompimento da banda inferior",
    "usd_brl_daily_move": "Movimento diário do dólar",
}

PRICE_SERIES = {
    "close_usd": "Fechamento",
    "sma_20": "Média de 20 horas",
    "bb_upper": "Banda superior",
    "bb_lower": "Banda inferior",
}

RETURN_SERIES = {
    "log_return_btc": "Efeito do BTC",
    "log_return_fx": "Efeito do câmbio",
    "log_return_brl": "Total",
}


def render(hours: pd.DataFrame, days: pd.DataFrame, alerts: pd.DataFrame) -> None:
    st.title("Real Return — Investidor")
    if hours.empty:
        st.info("O histórico está sendo carregado. Os dados aparecerão aqui em alguns minutos.")
        return

    latest = hours.iloc[-1]
    completed = days.loc[days["is_complete"] & days["log_return_brl"].notna()]
    effects = None
    if not completed.empty:
        day = completed.iloc[-1]
        effects = return_effects(day["log_return_brl"], day["log_return_btc"], day["log_return_fx"])

    columns = st.columns(4)
    columns[0].metric("BTC em reais", format_brl(latest["close_brl"]))
    columns[1].metric("BTC em dólar", format_usd(latest["close_usd"]))
    columns[2].metric(
        "Cotação usada",
        format_brl(latest["usd_brl_rate"]),
        format_date(latest["usd_brl_quote_date"]),
    )
    columns[3].metric(
        "Retorno do último dia completo",
        "—" if effects is None else format_percent(effects.total),
        None if effects is None else f"BTC {format_percent(effects.btc)} · câmbio {format_percent(effects.fx)}",
    )

    chart_hours = hours[["open_time", "close_brl", "rsi_14", *PRICE_SERIES]].astype(
        {"close_usd": "float64", "close_brl": "float64"}
    )
    chart_hours["open_time"] = (
        pd.to_datetime(chart_hours["open_time"], utc=True)
        .dt.tz_convert(SAO_PAULO)
        .dt.tz_localize(None)
    )
    price = alt.Chart(chart_hours.rename(columns=PRICE_SERIES)).encode(
        x=alt.X("open_time:T", title="Data e hora (Brasília)", axis=alt.Axis(format="%d/%m %H:%M"))
    )
    st.subheader("Bitcoin em dólar")
    st.altair_chart(
        price.transform_fold(
            list(PRICE_SERIES.values()), as_=["Série", "Valor"]
        ).mark_line().encode(y=alt.Y("Valor:Q", title="US$"), color="Série:N"),
        width="stretch",
    )

    st.subheader("Bitcoin em reais")
    st.altair_chart(
        price.mark_line(color="#1f77b4").encode(y=alt.Y("close_brl:Q", title="R$")),
        width="stretch",
    )

    if not completed.empty:
        decomposition = completed.loc[:, ["reference_date", "log_return_btc", "log_return_fx", "log_return_brl"]].copy()
        for column in ("log_return_btc", "log_return_fx", "log_return_brl"):
            decomposition[column] = decomposition[column].map(lambda value: return_effects(value, value, value).total)
        melted = decomposition.rename(columns=RETURN_SERIES).melt(
            "reference_date", var_name="Efeito", value_name="Retorno"
        )
        st.subheader("Decomposição diária")
        st.altair_chart(
            alt.Chart(melted).mark_bar().encode(
                x=alt.X("reference_date:T", title="Dia", axis=alt.Axis(format="%d/%m")),
                y=alt.Y("Retorno:Q", title="Efeito", axis=alt.Axis(format="%")),
                color="Efeito:N",
                xOffset="Efeito:N",
            ),
            width="stretch",
        )

    st.subheader("RSI")
    rsi = price.mark_line().encode(
        y=alt.Y("rsi_14:Q", title="RSI", scale=alt.Scale(domain=[0, 100]))
    )
    rules = alt.Chart(pd.DataFrame({"level": [30, 70]})).mark_rule(
        strokeDash=[4, 4]
    ).encode(y=alt.Y("level:Q", title="RSI"))
    st.altair_chart(rsi + rules, width="stretch")

    st.subheader("Últimos alertas")
    if alerts.empty:
        st.write("Nenhum alerta registrado.")
    else:
        table = alerts.copy()
        table["Data e hora"] = table["reference_time"].map(format_datetime)
        table["Tipo"] = table["alert_type"].map(ALERT_NAMES).fillna(table["alert_type"])
        st.table(
            table[["Data e hora", "Tipo", "message"]].map(escape_table_text).rename(columns={"message": "Mensagem"}),
            hide_index=True,
        )

    st.caption("Informação educativa. Não é recomendação de investimento.")
    st.caption("USDT considerado equivalente ao dólar.")
