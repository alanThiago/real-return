from datetime import datetime, timedelta, timezone
import logging
from typing import Any
from zoneinfo import ZoneInfo

import requests

from pipeline.clients.errors import InvalidJsonResponse
from pipeline.settings import get_settings

ENDPOINT = "/bcdata.sgs.1/dados"
SAO_PAULO = ZoneInfo("America/Sao_Paulo")
NO_VALUES_DETAIL = "Value(s) not found"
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
            "Banco Central returned invalid JSON: status=%s "
            "content_type=%r body=%r",
            response.status_code,
            response.headers.get("Content-Type"),
            response.text[:200],
        )
        raise InvalidJsonResponse(
            "Banco Central returned a successful response with invalid JSON",
            response=response,
        ) from error


def fetch(window: dict[str, str]) -> list[dict[str, Any]]:
    settings = get_settings()
    start = datetime.fromisoformat(window["start"]).astimezone(SAO_PAULO)
    end = (
        datetime.fromisoformat(window["end"]) - timedelta(microseconds=1)
    ).astimezone(SAO_PAULO)
    response = requests.get(
        f"{settings.bcb_sgs_base_url.rstrip('/')}{ENDPOINT}",
        headers=REQUEST_HEADERS,
        params={
            "formato": "json",
            "dataInicial": start.strftime("%d/%m/%Y"),
            "dataFinal": end.strftime("%d/%m/%Y"),
        },
        timeout=settings.http_timeout_seconds,
    )
    payload: list[dict[str, str]]
    if response.status_code == 404 and NO_VALUES_DETAIL in response.text:
        payload = []
    else:
        response.raise_for_status()
        payload = _json_payload(response)
    return [
        {
            "window_start": datetime.fromisoformat(window["start"])
            .astimezone(timezone.utc)
            .isoformat(),
            "window_end": datetime.fromisoformat(window["end"])
            .astimezone(timezone.utc)
            .isoformat(),
            "payload": payload,
        }
    ]
