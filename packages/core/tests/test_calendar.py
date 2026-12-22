from datetime import date

from core.calendar import (
    easter,
    is_business_day,
    last_business_days,
    national_holidays,
    previous_business_day,
)


def test_easter_known_years():
    assert easter(2024) == date(2024, 3, 31)
    assert easter(2025) == date(2025, 4, 20)
    assert easter(2026) == date(2026, 4, 5)


def test_national_holidays_for_2025():
    assert national_holidays(2025) == {
        date(2025, 1, 1),
        date(2025, 3, 3),
        date(2025, 3, 4),
        date(2025, 4, 18),
        date(2025, 4, 21),
        date(2025, 5, 1),
        date(2025, 6, 19),
        date(2025, 9, 7),
        date(2025, 10, 12),
        date(2025, 11, 2),
        date(2025, 11, 15),
        date(2025, 11, 20),
        date(2025, 12, 25),
    }


def test_is_business_day():
    assert not is_business_day(date(2025, 4, 21))
    assert not is_business_day(date(2025, 4, 20))
    assert is_business_day(date(2025, 4, 22))


def test_black_awareness_day_became_national_holiday_in_2024():
    assert is_business_day(date(2023, 11, 20))
    assert not is_business_day(date(2024, 11, 20))


def test_previous_business_day_crosses_carnival():
    assert previous_business_day(date(2025, 3, 5)) == date(2025, 2, 28)


def test_last_business_days_in_normal_week():
    assert last_business_days(date(2025, 12, 5), 3) == [
        date(2025, 12, 3),
        date(2025, 12, 4),
        date(2025, 12, 5),
    ]


def test_last_business_days_crosses_weekend():
    assert last_business_days(date(2025, 12, 8), 3) == [
        date(2025, 12, 4),
        date(2025, 12, 5),
        date(2025, 12, 8),
    ]


def test_last_business_days_crosses_holiday():
    assert last_business_days(date(2025, 4, 22), 3) == [
        date(2025, 4, 16),
        date(2025, 4, 17),
        date(2025, 4, 22),
    ]
