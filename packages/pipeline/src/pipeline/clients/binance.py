from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
import logging
from typing import Any

import requests

from pipeline.clients.errors import InvalidJsonResponse
from pipeline.settings import get_settings

ENDPOINT = "/api/v3/klines"
SYMBOL = "BTCUSDT"
INTERVAL = "1h"
MAX_CANDLES_PER_PAGE = 1_000
PAGE_DURATION = timedelta(hours=MAX_CANDLES_PER_PAGE)
REQUEST_HEADERS = {
    "Cache-Control": "no-cache",
    "Accept": "application/json",
}
logger = logging.getLogger(__name__)


def _json_payload(response: requests.Response) -> Any:
    try:
        return response.json()
    except ValueError as error:
        logger.warning(
            "Binance returned invalid JSON: status=%s content_type=%r body=%r",
            response.status_code,
            response.headers.get("Content-Type"),
            response.text[:200],
        )
        raise InvalidJsonResponse(
            "Binance returned a successful response with invalid JSON",
            response=response,
        ) from error


def paginate_window(start: datetime, end: datetime) -> Iterator[tuple[datetime, datetime]]:
    current = start
    while current < end:
        page_end = min(current + PAGE_DURATION, end)
        yield current, page_end
        current = page_end


def fetch(window: dict[str, str]) -> list[dict[str, Any]]:
    settings = get_settings()
    start = datetime.fromisoformat(window["start"])
    end = datetime.fromisoformat(window["end"])
    pages = []
    for page_start, page_end in paginate_window(start, end):
        response = requests.get(
            f"{settings.binance_base_url.rstrip('/')}{ENDPOINT}",
            headers=REQUEST_HEADERS,
            params={
                "symbol": SYMBOL,
                "interval": INTERVAL,
                "startTime": int(page_start.timestamp() * 1_000),
                "endTime": int(page_end.timestamp() * 1_000) - 1,
                "limit": MAX_CANDLES_PER_PAGE,
            },
            timeout=settings.http_timeout_seconds,
        )
        response.raise_for_status()
        pages.append(
            {
                "window_start": page_start.astimezone(timezone.utc).isoformat(),
                "window_end": page_end.astimezone(timezone.utc).isoformat(),
                "payload": _json_payload(response),
            }
        )
    return pages
