from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

import requests

from pipeline.settings import get_settings

ENDPOINT = "/bcdata.sgs.1/dados"
SAO_PAULO = ZoneInfo("America/Sao_Paulo")
NO_VALUES_DETAIL = "Value(s) not found"


def fetch(window: dict[str, str]) -> list[dict[str, Any]]:
    settings = get_settings()
    start = datetime.fromisoformat(window["start"]).astimezone(SAO_PAULO)
    end = (
        datetime.fromisoformat(window["end"]) - timedelta(microseconds=1)
    ).astimezone(SAO_PAULO)
    response = requests.get(
        f"{settings.bcb_sgs_base_url.rstrip('/')}{ENDPOINT}",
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
        payload = response.json()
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
