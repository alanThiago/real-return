from datetime import datetime, timezone
from typing import Any

import pytest
import requests

from pipeline.clients import bcb, binance
from pipeline.clients.errors import InvalidJsonResponse
from pipeline.clients.binance import paginate_window
from pipeline.ingestion.resilience import (
    is_unavailability,
    should_use_sample,
)


class FakeResponse:
    def __init__(
        self,
        status_code: int,
        payload: Any = None,
        text: str = "",
        content_type: str = "application/json",
        json_error: bool = False,
    ) -> None:
        self.status_code = status_code
        self._payload = payload
        self.text = text
        self.headers = {"Content-Type": content_type}
        self.json_error = json_error

    def json(self) -> Any:
        if self.json_error:
            raise ValueError("invalid JSON")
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
    assert captured["headers"] == {
        "Cache-Control": "no-cache",
        "Accept": "application/json",
    }


def test_binance_requests_uncached_json(monkeypatch):
    captured: dict[str, Any] = {}

    def fake_get(url, **kwargs):
        captured["url"] = url
        captured.update(kwargs)
        return FakeResponse(200, payload=[])

    monkeypatch.setattr(requests, "get", fake_get)

    pages = binance.fetch(WINDOW)

    assert len(pages) == 1
    assert captured["headers"] == {
        "Cache-Control": "no-cache",
        "Accept": "application/json",
    }


@pytest.mark.parametrize("client", [bcb, binance])
def test_non_json_success_is_unavailability_with_retry_and_last_attempt_sample(
    monkeypatch, caplog, client
):
    body = (
        "<html>temporary maintenance</html>"
        + "x" * 200
        + "SHOULD_NOT_APPEAR"
    )
    response = FakeResponse(
        200,
        text=body,
        content_type="text/html; charset=utf-8",
        json_error=True,
    )
    monkeypatch.setattr(requests, "get", lambda *args, **kwargs: response)

    with pytest.raises(InvalidJsonResponse) as captured:
        client.fetch(WINDOW)

    error = captured.value
    assert is_unavailability(error)
    assert not should_use_sample(error, try_number=3, retries=3)
    assert should_use_sample(error, try_number=4, retries=3)
    assert "status=200" in caplog.text
    assert "text/html; charset=utf-8" in caplog.text
    assert body[:200] in caplog.text
    assert "SHOULD_NOT_APPEAR" not in caplog.text


@pytest.mark.parametrize("client", [bcb, binance])
def test_html_not_found_remains_non_retryable(monkeypatch, client):
    response = FakeResponse(
        404,
        text="<html>Not found</html>",
        content_type="text/html",
        json_error=True,
    )
    monkeypatch.setattr(requests, "get", lambda *args, **kwargs: response)

    with pytest.raises(requests.HTTPError) as captured:
        client.fetch(WINDOW)

    assert not is_unavailability(captured.value)
