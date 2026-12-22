from datetime import datetime, timezone

from pipeline.ingestion.windows import (
    btc_window,
    historical_window,
    manual_hour_window,
    usd_brl_window,
)


def test_btc_window_uses_data_interval():
    start = datetime(2025, 12, 1, 10, tzinfo=timezone.utc)
    end = datetime(2025, 12, 1, 11, tzinfo=timezone.utc)
    assert btc_window(start, end) == {
        "start": "2025-12-01T10:00:00+00:00",
        "end": "2025-12-01T11:00:00+00:00",
    }


def test_usd_window_crosses_weekend_and_converts_timezone():
    window = usd_brl_window(datetime(2025, 12, 8, 22, tzinfo=timezone.utc))
    assert window == {
        "start": "2025-12-02T03:00:00+00:00",
        "end": "2025-12-09T03:00:00+00:00",
    }


def test_usd_window_crosses_holiday():
    window = usd_brl_window(datetime(2025, 4, 22, 22, tzinfo=timezone.utc))
    assert window == {
        "start": "2025-04-14T03:00:00+00:00",
        "end": "2025-04-23T03:00:00+00:00",
    }


def test_historical_window_rounds_run_after_down_to_hour():
    window = historical_window(
        datetime(2025, 12, 8, 22, 47, 12, tzinfo=timezone.utc), 90
    )
    assert window == {
        "start": "2025-09-09T22:00:00+00:00",
        "end": "2025-12-08T22:00:00+00:00",
    }


def test_manual_hour_window_uses_previous_closed_hour():
    assert manual_hour_window(
        datetime(2025, 12, 8, 22, 47, 12, tzinfo=timezone.utc)
    ) == {
        "start": "2025-12-08T21:00:00+00:00",
        "end": "2025-12-08T22:00:00+00:00",
    }
