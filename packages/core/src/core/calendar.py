from datetime import date, timedelta


def last_business_days(end: date, count: int) -> list[date]:
    """Return weekdays through ``end`` in ascending order.

    For this delivery, business days are Monday through Friday. Brazilian
    national holidays will be added in phase 6.
    """
    if count < 1:
        raise ValueError("count must be greater than zero")
    days: list[date] = []
    current = end
    while len(days) < count:
        if current.weekday() < 5:
            days.append(current)
        current -= timedelta(days=1)
    return list(reversed(days))
