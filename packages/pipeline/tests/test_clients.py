from datetime import datetime, timezone
from typing import Any

import pytest
import requests

from pipeline.clients import bcb
from pipeline.clients.binance import paginate_window


class FakeResponse:
    def __init__(
        self,
        status_code: int,
        payload: Any = None,
        text: str = "",
    ) -> None:
        self.status_code = status_code
        self._payload = payload
        self.text = text

    def json(self) -> Any:
        return self._payload

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")


WINDOW = {
    "start": "2025-12-01T03:00:00+00:00",
    "end": "2025-12-04T03:00:00+00:00",
}


def test_binance_paginates_2160_hours_without_gaps_or_overlap():
    start = datetime(2025, 1, 1, tzinfo=timezone.utc)
    end = datetime(2025, 4, 1, tzinfo=timezone.utc)
    pages = list(paginate_window(start, end))
    assert len(pages) == 3
    assert [int((page_end - page_start).total_seconds() / 3600) for page_start, page_end in pages] == [1000, 1000, 160]
    assert pages[0][0] == start
    assert pages[-1][1] == end
    assert pages[0][1] == pages[1][0]
    assert pages[1][1] == pages[2][0]


def test_bcb_returns_empty_page_for_no_values_response(monkeypatch):
    response = FakeResponse(
        404,
        payload={
            "erro": {
                "statusCode": 404,
                "detail": "SGSNegocioException: Value(s) not found",
            }
        },
        text='{"erro":{"detail":"Value(s) not found"}}',
    )
    monkeypatch.setattr(requests, "get", lambda *args, **kwargs: response)

    assert bcb.fetch(WINDOW) == [
        {
            "window_start": WINDOW["start"],
            "window_end": WINDOW["end"],
            "payload": [],
        }
    ]


@pytest.mark.parametrize(
    "body",
    ["<html>Not found</html>", '{"erro":{"detail":"Unknown series"}}', ""],
)
def test_bcb_raises_for_unrecognized_not_found_response(monkeypatch, body):
    response = FakeResponse(404, text=body)
    monkeypatch.setattr(requests, "get", lambda *args, **kwargs: response)

    with pytest.raises(requests.HTTPError, match="HTTP 404"):
        bcb.fetch(WINDOW)


def test_bcb_raises_for_server_error(monkeypatch):
    response = FakeResponse(500, text="Internal Server Error")
    monkeypatch.setattr(requests, "get", lambda *args, **kwargs: response)

    with pytest.raises(requests.HTTPError, match="HTTP 500"):
        bcb.fetch(WINDOW)


def test_bcb_returns_payload_and_sends_sao_paulo_date_range(monkeypatch):
    payload = [{"data": "01/12/2025", "valor": "5.3469"}]
    captured: dict[str, Any] = {}

    def fake_get(url, **kwargs):
        captured["url"] = url
        captured.update(kwargs)
        return FakeResponse(200, payload=payload, text="successful response")

    monkeypatch.setattr(requests, "get", fake_get)

    assert bcb.fetch(WINDOW) == [
        {
            "window_start": WINDOW["start"],
            "window_end": WINDOW["end"],
            "payload": payload,
        }
    ]
    assert captured["params"] == {
        "formato": "json",
        "dataInicial": "01/12/2025",
        "dataFinal": "03/12/2025",
    }
