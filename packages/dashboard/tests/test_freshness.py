from datetime import date, datetime, timedelta, timezone

from dashboard.freshness import btc_freshness, usd_freshness


def test_btc_is_current_within_two_hours_after_close():
    now = datetime(2025, 4, 22, 15, tzinfo=timezone.utc)
    result = btc_freshness(datetime(2025, 4, 22, 12, tzinfo=timezone.utc), now)
    assert result.state == "Em dia"
    assert result.age == timedelta(hours=2)


def test_btc_is_late_after_two_hours():
    now = datetime(2025, 4, 22, 15, 0, 1, tzinfo=timezone.utc)
    result = btc_freshness(datetime(2025, 4, 22, 12, tzinfo=timezone.utc), now)
    assert result.state == "Atrasado"


def test_usd_is_current_on_monday_morning_with_friday_quote():
    now = datetime(2025, 4, 14, 12, tzinfo=timezone.utc)
    assert usd_freshness(date(2025, 4, 11), now).state == "Em dia"


def test_usd_is_current_after_holiday():
    now = datetime(2025, 4, 22, 12, tzinfo=timezone.utc)
    assert usd_freshness(date(2025, 4, 17), now).state == "Em dia"


def test_usd_is_late():
    now = datetime(2025, 4, 23, 12, tzinfo=timezone.utc)
    assert usd_freshness(date(2025, 4, 17), now).state == "Atrasado"
