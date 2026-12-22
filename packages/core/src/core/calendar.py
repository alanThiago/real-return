from datetime import date, timedelta


def easter(year: int) -> date:
    """Return Gregorian Easter Sunday using Meeus/Jones/Butcher."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    correction = (a + 11 * h + 22 * ((32 + 2 * e + 2 * i - h - k) % 7)) // 451
    value = h + ((32 + 2 * e + 2 * i - h - k) % 7) - 7 * correction + 114
    month = value // 31
    day = value % 31 + 1
    return date(year, month, day)


def national_holidays(year: int) -> set[date]:
    """Return the national and movable holidays adopted by the product."""
    easter_sunday = easter(year)
    holidays = {
        date(year, 1, 1),
        easter_sunday - timedelta(days=48),
        easter_sunday - timedelta(days=47),
        easter_sunday - timedelta(days=2),
        date(year, 4, 21),
        date(year, 5, 1),
        easter_sunday + timedelta(days=60),
        date(year, 9, 7),
        date(year, 10, 12),
        date(year, 11, 2),
        date(year, 11, 15),
        date(year, 12, 25),
    }
    # Law 14,759/2023 made Black Awareness Day a national holiday from 2024.
    if year >= 2024:
        holidays.add(date(year, 11, 20))
    return holidays


def is_business_day(day: date) -> bool:
    """Return whether ``day`` is a weekday outside the holiday calendar."""
    return day.weekday() < 5 and day not in national_holidays(day.year)


def previous_business_day(day: date) -> date:
    """Return the business day strictly before ``day``."""
    candidate = day - timedelta(days=1)
    while not is_business_day(candidate):
        candidate -= timedelta(days=1)
    return candidate


def last_business_days(end: date, count: int) -> list[date]:
    """Return business days through ``end`` in ascending order."""
    if count < 1:
        raise ValueError("count must be greater than zero")
    days: list[date] = []
    current = end
    while len(days) < count:
        if is_business_day(current):
            days.append(current)
        current -= timedelta(days=1)
    return list(reversed(days))
