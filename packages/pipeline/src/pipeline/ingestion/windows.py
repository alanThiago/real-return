from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from core.calendar import last_business_days

SAO_PAULO = ZoneInfo("America/Sao_Paulo")


def serialize_window(start: datetime, end: datetime) -> dict[str, str]:
    return {
        "start": start.astimezone(timezone.utc).isoformat(),
        "end": end.astimezone(timezone.utc).isoformat(),
    }


def btc_window(data_interval_start: datetime, data_interval_end: datetime) -> dict[str, str]:
    return serialize_window(data_interval_start, data_interval_end)


def manual_hour_window(run_after: datetime) -> dict[str, str]:
    end = run_after.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0)
    return serialize_window(end - timedelta(hours=1), end)


def usd_brl_window(data_interval_end: datetime) -> dict[str, str]:
    end_date = data_interval_end.astimezone(SAO_PAULO).date()
    days = last_business_days(end_date, 5)
    start = datetime.combine(days[0], time.min, SAO_PAULO)
    end = datetime.combine(days[-1] + timedelta(days=1), time.min, SAO_PAULO)
    return serialize_window(start, end)


def historical_window(run_after: datetime, days: int) -> dict[str, str]:
    end = run_after.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0)
    return serialize_window(end - timedelta(days=days), end)


def local_date_range(window: dict[str, str]) -> tuple[date, date]:
    start = datetime.fromisoformat(window["start"]).astimezone(SAO_PAULO).date()
    end = (
        datetime.fromisoformat(window["end"]) - timedelta(microseconds=1)
    ).astimezone(SAO_PAULO).date()
    return start, end
