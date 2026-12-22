from datetime import date, datetime, timedelta
from decimal import Decimal
import re
from zoneinfo import ZoneInfo


SAO_PAULO = ZoneInfo("America/Sao_Paulo")


def escape_table_text(value: str) -> str:
    """Escape Markdown punctuation, including Streamlit shortcode delimiters."""
    return re.sub(r"([\\`*_{}\[\]()#+.!|<>:&~])", r"\\\1", value)


def _number(value: float | Decimal, decimals: int) -> str:
    rendered = f"{value:,.{decimals}f}"
    return rendered.translate(str.maketrans({",": ".", ".": ","}))


def format_brl(value: float | Decimal) -> str:
    return f"R$ {_number(value, 2)}"


def format_usd(value: float | Decimal) -> str:
    return f"US$ {_number(value, 2)}"


def format_percent(value: float) -> str:
    return f"{_number(value * 100, 2)}%"


def format_datetime(value: datetime) -> str:
    return value.astimezone(SAO_PAULO).strftime("%d/%m/%Y %H:%M")


def format_date(value: date) -> str:
    return value.strftime("%d/%m/%Y")


def format_age(value: timedelta | None) -> str:
    if value is None:
        return "sem referência"
    seconds = max(0, int(value.total_seconds()))
    days, remainder = divmod(seconds, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes = remainder // 60
    if days:
        return f"{days}d {hours}h"
    if hours:
        return f"{hours}h {minutes}min"
    return f"{minutes}min"
