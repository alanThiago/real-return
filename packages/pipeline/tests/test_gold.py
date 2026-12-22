from datetime import date, datetime, timezone
from decimal import Decimal
import math
from types import SimpleNamespace

import pandas as pd
import pytest
from jinja2 import Template

from pipeline.dags.gold import GOLD_QUALITY_GATES
from pipeline.gold import (
    ALERT_COLUMNS,
    HOURLY_COLUMNS,
    add_technical_indicators,
    build_alerts,
    build_daily_returns,
    build_hourly_metrics,
    earliest_changed_date,
    records_without_nan,
    stale_alert_keys,
    wilder_rsi,
)


@pytest.mark.parametrize("run_started_at", [None, "2026-12-22T12:00:00+00:00"])
def test_silver_candle_gate_renders_run_start_cutoff(run_started_at):
    gate = next(
        gate for gate in GOLD_QUALITY_GATES
        if gate.task_id == "check_silver_candles_in_hourly_metrics"
    )
    plan = {"recompute_from": "2026-12-22"}
    if run_started_at is not None:
        plan["run_started_at"] = run_started_at
    ti = SimpleNamespace(xcom_pull=lambda *, task_ids: plan)
    sql = Template(gate.sql).render(ti=ti)
    if run_started_at is None:
        assert "candles.updated_at" not in sql
    else:
        assert f"candles.updated_at <= '{run_started_at}'::timestamptz" in sql


def candle(open_time, reference_date, close="100.00000000", origin="api"):
    return {
        "symbol": "BTCUSDT",
        "open_time": datetime.fromisoformat(open_time),
        "reference_date": reference_date,
        "close": Decimal(close),
        "origin": origin,
    }


def quote(quote_date, rate="5.0000", origin="api"):
    return {
        "quote_date": quote_date,
        "rate": Decimal(rate),
        "origin": origin,
    }


def hourly_row(
    open_time,
    reference_date,
    close_usd="100.00000000",
    rate="5.0000",
    origin="api",
):
    close = Decimal(close_usd)
    usd_rate = Decimal(rate)
    return {
        "symbol": "BTCUSDT",
        "open_time": datetime.fromisoformat(open_time),
        "reference_date": reference_date,
        "close_usd": close,
        "usd_brl_rate": usd_rate,
        "usd_brl_quote_date": reference_date,
        "close_brl": close * usd_rate,
        "origin": origin,
    }


def test_asof_join_uses_same_day_and_previous_business_day():
    friday = date(2026, 12, 18)
    saturday = date(2026, 12, 19)
    sunday = date(2026, 12, 20)
    holiday = date(2026, 12, 25)
    candles = pd.DataFrame(
        [
            candle("2026-12-18T12:00:00+00:00", friday),
            candle("2026-12-19T12:00:00+00:00", saturday),
            candle("2026-12-20T12:00:00+00:00", sunday),
            candle("2026-12-25T12:00:00+00:00", holiday),
        ]
    )
    quotes = pd.DataFrame(
        [quote(friday, "5.1000"), quote(date(2026, 12, 24), "5.2000")]
    )

    result, rejected = build_hourly_metrics(candles, quotes, friday)

    assert rejected == 0
    assert result["usd_brl_quote_date"].tolist() == [
        friday,
        friday,
        friday,
        date(2026, 12, 24),
    ]


def test_candle_before_first_quote_is_rejected():
    day = date(2026, 12, 18)
    result, rejected = build_hourly_metrics(
        pd.DataFrame([candle("2026-12-18T12:00:00+00:00", day)]),
        pd.DataFrame([quote(date(2026, 12, 19))]),
        day,
    )

    assert result.empty
    assert rejected == 1


def test_close_brl_uses_decimal_exactly_without_float():
    day = date(2026, 12, 18)
    close = Decimal("98765.43210000")
    rate = Decimal("5.1234")
    result, _ = build_hourly_metrics(
        pd.DataFrame(
            [candle("2026-12-18T12:00:00+00:00", day, str(close))]
        ),
        pd.DataFrame([quote(day, str(rate))]),
        day,
    )

    assert result.iloc[0]["close_brl"] == close * rate
    assert isinstance(result.iloc[0]["close_usd"], Decimal)
    assert isinstance(result.iloc[0]["usd_brl_rate"], Decimal)
    assert isinstance(result.iloc[0]["close_brl"], Decimal)


def test_last_candle_uses_sao_paulo_day_across_utc_midnight():
    day = date(2026, 12, 18)
    rows = pd.DataFrame(
        [
            hourly_row("2026-12-19T01:00:00+00:00", day, "100"),
            hourly_row("2026-12-19T02:00:00+00:00", day, "110"),
            hourly_row(
                "2026-12-19T03:00:00+00:00", date(2026, 12, 19), "120"
            ),
        ]
    )

    result = build_daily_returns(rows, day)

    friday = result.loc[result["reference_date"] == day].iloc[0]
    assert friday["close_usd"] == Decimal("110")
    assert friday["is_complete"]


def test_log_return_decomposition_matches_brl_return():
    first = date(2026, 12, 18)
    second = date(2026, 12, 19)
    rows = pd.DataFrame(
        [
            hourly_row("2026-12-19T02:00:00+00:00", first, "100", "5.0"),
            hourly_row("2026-12-20T02:00:00+00:00", second, "105", "4.8"),
        ]
    )

    result = build_daily_returns(rows, first)
    current = result.iloc[1]
    previous = result.iloc[0]
    direct = math.log(float(current["close_brl"] / previous["close_brl"]))

    assert current["log_return_btc"] + current["log_return_fx"] == pytest.approx(
        direct, abs=1e-12
    )
    assert current["log_return_brl"] == pytest.approx(direct, abs=1e-12)


def test_first_day_returns_are_null():
    day = date(2026, 12, 18)
    result = build_daily_returns(
        pd.DataFrame(
            [hourly_row("2026-12-19T02:00:00+00:00", day)]
        ),
        day,
    )

    assert result.iloc[0][
        ["log_return_btc", "log_return_fx", "log_return_brl"]
    ].isna().all()


@pytest.mark.parametrize(
    ("open_time", "expected"),
    [
        ("2026-12-19T02:00:00+00:00", True),
        ("2026-12-19T01:00:00+00:00", False),
    ],
)
def test_day_is_complete_only_with_23h_sao_paulo_candle(open_time, expected):
    day = date(2026, 12, 18)
    result = build_daily_returns(
        pd.DataFrame([hourly_row(open_time, day)]), day
    )

    assert bool(result.iloc[0]["is_complete"]) is expected


def test_sample_origin_propagates_from_quote_candle_and_any_candle_in_day():
    day = date(2026, 12, 18)
    hourly, _ = build_hourly_metrics(
        pd.DataFrame(
            [candle("2026-12-18T12:00:00+00:00", day, origin="sample")]
        ),
        pd.DataFrame([quote(day)]),
        day,
    )
    quote_sample, _ = build_hourly_metrics(
        pd.DataFrame([candle("2026-12-18T13:00:00+00:00", day)]),
        pd.DataFrame([quote(day, origin="sample")]),
        day,
    )
    daily = build_daily_returns(
        pd.concat([hourly, quote_sample], ignore_index=True), day
    )

    assert hourly.iloc[0]["origin"] == "sample"
    assert quote_sample.iloc[0]["origin"] == "sample"
    assert daily.iloc[0]["origin"] == "sample"


def test_earliest_changed_date_with_and_without_watermark():
    before = datetime(2026, 12, 18, tzinfo=timezone.utc)
    after = datetime(2026, 12, 20, tzinfo=timezone.utc)
    watermark = datetime(2026, 12, 19, tzinfo=timezone.utc)
    candles = pd.DataFrame(
        [
            {"reference_date": date(2026, 12, 1), "updated_at": before},
            {"reference_date": date(2026, 12, 20), "updated_at": after},
        ]
    )
    quotes = pd.DataFrame(
        [
            {"quote_date": date(2026, 11, 30), "updated_at": before},
            {"quote_date": date(2026, 12, 18), "updated_at": after},
        ]
    )

    assert earliest_changed_date(candles, quotes, None) == date(2026, 11, 30)
    assert earliest_changed_date(candles, quotes, watermark) == date(2026, 12, 18)


def test_earliest_changed_date_is_null_when_nothing_changed():
    updated_at = datetime(2026, 12, 18, tzinfo=timezone.utc)
    watermark = datetime(2026, 12, 19, tzinfo=timezone.utc)
    candles = pd.DataFrame(
        [{"reference_date": date(2026, 12, 1), "updated_at": updated_at}]
    )
    quotes = pd.DataFrame(
        [{"quote_date": date(2026, 12, 1), "updated_at": updated_at}]
    )

    assert earliest_changed_date(candles, quotes, watermark) is None


def test_watermark_lookback_includes_only_changes_within_margin():
    watermark = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)
    candles = pd.DataFrame(
        [
            {
                "reference_date": date(2026, 12, 18),
                "updated_at": datetime(
                    2026, 12, 19, 11, 55, tzinfo=timezone.utc
                ),
            },
            {
                "reference_date": date(2026, 12, 17),
                "updated_at": datetime(
                    2026, 12, 19, 11, 49, tzinfo=timezone.utc
                ),
            },
        ]
    )
    quotes = pd.DataFrame(columns=["quote_date", "updated_at"])

    assert earliest_changed_date(candles, quotes, watermark, 10) == date(
        2026, 12, 18
    )
    assert earliest_changed_date(candles, quotes, watermark, 4) is None


def indicator_rows(closes, start="2026-12-01T00:00:00+00:00"):
    start_time = datetime.fromisoformat(start)
    rows = []
    for position, close in enumerate(closes):
        open_time = start_time + pd.Timedelta(hours=position)
        rows.append(
            {
                "symbol": "BTCUSDT",
                "open_time": open_time,
                "reference_date": open_time.date(),
                "close_usd": Decimal(str(close)),
                "usd_brl_rate": Decimal("5"),
                "usd_brl_quote_date": open_time.date(),
                "close_brl": Decimal(str(close)) * Decimal("5"),
                "sma_20": None,
                "sma_50": None,
                "rsi_14": None,
                "bb_upper": None,
                "bb_lower": None,
                "origin": "api",
            }
        )
    return pd.DataFrame(rows, columns=HOURLY_COLUMNS)


def reference_rsi(values):
    window = values[-101:]
    if len(window) < 15:
        return None
    changes = [current - previous for previous, current in zip(window, window[1:])]
    gains = [change if change > 0 else 0.0 for change in changes]
    losses = [-change if change < 0 else 0.0 for change in changes]
    average_gain = sum(gains[:14]) / 14
    average_loss = sum(losses[:14]) / 14
    for gain, loss in zip(gains[14:], losses[14:]):
        average_gain = (average_gain * 13 + gain) / 14
        average_loss = (average_loss * 13 + loss) / 14
    if average_loss == 0:
        return 50.0 if average_gain == 0 else 100.0
    return 100 - 100 / (1 + average_gain / average_loss)


def test_sma_and_bollinger_match_population_reference():
    closes = [float(value) for value in range(1, 61)]
    result = add_technical_indicators(indicator_rows(closes))
    window = closes[-20:]
    mean = sum(window) / len(window)
    population_std = math.sqrt(
        sum((value - mean) ** 2 for value in window) / len(window)
    )

    assert result.iloc[18][["sma_20", "bb_upper", "bb_lower"]].isna().all()
    assert result.iloc[48]["sma_50"] is None or pd.isna(result.iloc[48]["sma_50"])
    assert result.iloc[-1]["sma_20"] == pytest.approx(mean)
    assert result.iloc[-1]["sma_50"] == pytest.approx(sum(closes[-50:]) / 50)
    assert result.iloc[-1]["bb_upper"] == pytest.approx(mean + 2 * population_std)
    assert result.iloc[-1]["bb_lower"] == pytest.approx(mean - 2 * population_std)


def test_wilder_rsi_matches_loop_reference_and_edge_cases():
    values = [
        44.0,
        44.15,
        43.9,
        44.35,
        44.8,
        44.6,
        45.1,
        44.9,
        45.4,
        45.0,
        45.25,
        45.7,
        45.5,
        46.0,
        45.8,
        46.4,
        46.1,
        46.8,
        46.5,
        47.0,
    ]

    assert wilder_rsi(values) == pytest.approx(reference_rsi(values))
    assert wilder_rsi([float(value) for value in range(15)]) == 100.0
    assert wilder_rsi([1.0] * 15) == 50.0
    assert wilder_rsi([float(value) for value in range(14)]) is None


def test_indicators_are_identical_with_exactly_100_warmup_candles():
    closes = [
        100 + position * 0.1 + math.sin(position / 3)
        for position in range(240)
    ]
    full = add_technical_indicators(indicator_rows(closes))
    partial = add_technical_indicators(
        indicator_rows(closes[100:], "2026-12-05T04:00:00+00:00")
    )
    columns = ["sma_20", "sma_50", "rsi_14", "bb_upper", "bb_lower"]

    pd.testing.assert_frame_equal(
        full.iloc[200:][columns].reset_index(drop=True),
        partial.iloc[100:][columns].reset_index(drop=True),
    )


def alert_hourly_rows(rsi_values, start="2026-12-18T03:00:00+00:00"):
    start_time = datetime.fromisoformat(start)
    return pd.DataFrame(
        [
            {
                "symbol": "BTCUSDT",
                "open_time": start_time + pd.Timedelta(hours=position),
                "reference_date": date(2026, 12, 18),
                "close_usd": Decimal("98123.45"),
                "sma_20": 100000.0,
                "sma_50": 100000.0,
                "rsi_14": rsi,
                "bb_upper": 110000.0,
                "bb_lower": 90000.0,
            }
            for position, rsi in enumerate(rsi_values)
        ]
    )


def empty_daily_alert_inputs():
    return pd.DataFrame(
        columns=[
            "symbol",
            "reference_date",
            "usd_brl_quote_date",
            "log_return_fx",
        ]
    )


def test_continuing_alert_condition_fires_once_and_reentry_fires_again():
    day = date(2026, 12, 18)
    continuing = build_alerts(
        alert_hourly_rows([60, 71, 72, 73, 74, 75]),
        empty_daily_alert_inputs(),
        day,
    )
    reentry = build_alerts(
        alert_hourly_rows([60, 71, 72, 65, 73]),
        empty_daily_alert_inputs(),
        day,
    )

    assert continuing["alert_type"].tolist() == ["rsi_overbought"]
    assert reentry["alert_type"].tolist() == [
        "rsi_overbought",
        "rsi_overbought",
    ]


def test_null_previous_indicator_counts_as_condition_entry():
    result = build_alerts(
        alert_hourly_rows([None, 72]),
        empty_daily_alert_inputs(),
        date(2026, 12, 18),
    )

    assert len(result) == 1
    assert result.iloc[0]["message"] == "RSI entrou em sobrecompra: 72,0"


def test_alert_messages_format_currency_and_fx_in_portuguese():
    hourly = alert_hourly_rows([50])
    hourly.loc[0, "close_usd"] = Decimal("120000.50")
    daily = pd.DataFrame(
        [
            {
                "symbol": "BTCUSDT",
                "reference_date": date(2026, 12, 17),
                "usd_brl_quote_date": date(2026, 12, 17),
                "log_return_fx": 0.0,
            },
            {
                "symbol": "BTCUSDT",
                "reference_date": date(2026, 12, 18),
                "usd_brl_quote_date": date(2026, 12, 18),
                "log_return_fx": 0.0123,
            },
        ]
    )

    result = build_alerts(hourly, daily, date(2026, 12, 18))

    assert "BTC fechou acima da banda superior: US$ 120.000,50" in result["message"].tolist()
    assert "Dólar subiu 1,23% no dia (cotação de 18/12/2026)" in result["message"].tolist()


def test_unchanged_weekend_quote_does_not_create_daily_fx_alerts():
    friday = date(2026, 12, 18)
    daily = pd.DataFrame(
        [
            {
                "symbol": "BTCUSDT",
                "reference_date": reference_date,
                "usd_brl_quote_date": friday,
                "log_return_fx": 0.02,
            }
            for reference_date in (
                friday,
                date(2026, 12, 19),
                date(2026, 12, 20),
            )
        ]
    )

    result = build_alerts(
        alert_hourly_rows([]), daily, date(2026, 12, 18)
    )

    assert result.empty


def test_stale_alerts_only_include_missing_keys_inside_interval():
    interval_start = datetime(2026, 12, 18, 3, tzinfo=timezone.utc)
    outside = ("rsi_overbought", "BTCUSDT", interval_start - pd.Timedelta(hours=1))
    retained = ("rsi_overbought", "BTCUSDT", interval_start)
    stale = ("rsi_oversold", "BTCUSDT", interval_start + pd.Timedelta(hours=1))
    current = pd.DataFrame(
        [
            dict(zip(ALERT_COLUMNS[:3], key))
            for key in (outside, retained, stale)
        ]
    )
    replacement = pd.DataFrame(
        [dict(zip(ALERT_COLUMNS[:3], retained))], columns=ALERT_COLUMNS
    )

    assert stale_alert_keys(current, replacement, interval_start) == {stale}


def test_pandas_missing_values_are_written_as_sql_nulls():
    records = records_without_nan(
        pd.DataFrame([{"indicator": float("nan"), "return": None}])
    )

    assert records == [{"indicator": None, "return": None}]
