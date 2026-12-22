from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from core.calendar import previous_business_day


SAO_PAULO = ZoneInfo("America/Sao_Paulo")


@dataclass(frozen=True)
class Freshness:
    state: str
    reference: datetime | date | None
    age: timedelta | None


def btc_freshness(last_open_time: datetime | None, now: datetime) -> Freshness:
    if last_open_time is None:
        return Freshness("Atrasado", None, None)
    closed_at = last_open_time + timedelta(hours=1)
    age = now.astimezone(ZoneInfo("UTC")) - closed_at.astimezone(ZoneInfo("UTC"))
    return Freshness("Em dia" if age <= timedelta(hours=2) else "Atrasado", closed_at, age)


def usd_freshness(last_quote_date: date | None, now: datetime) -> Freshness:
    today = now.astimezone(SAO_PAULO).date()
    expected = previous_business_day(today)
    age = None if last_quote_date is None else timedelta(days=(today - last_quote_date).days)
    state = "Em dia" if last_quote_date is not None and last_quote_date >= expected else "Atrasado"
    return Freshness(state, last_quote_date, age)
