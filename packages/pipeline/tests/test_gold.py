from datetime import date, datetime, timezone
from decimal import Decimal
import math

import pandas as pd
import pytest

from pipeline.gold import (
    build_daily_returns,
    build_hourly_metrics,
    earliest_changed_date,
)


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
