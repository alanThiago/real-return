from datetime import date

from core.calendar import last_business_days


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
