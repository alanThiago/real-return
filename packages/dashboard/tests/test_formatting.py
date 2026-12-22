from datetime import datetime, timezone

from dashboard.formatting import (
    format_brl,
    format_datetime,
    format_percent,
    format_usd,
)


def test_brazilian_numbers():
    assert format_brl(1234.56) == "R$ 1.234,56"
    assert format_usd(1234.56) == "US$ 1.234,56"
    assert format_percent(0.0123) == "1,23%"


def test_datetime_uses_sao_paulo_timezone():
    value = datetime(2025, 4, 22, 15, 30, tzinfo=timezone.utc)
    assert format_datetime(value) == "22/04/2025 12:30"
