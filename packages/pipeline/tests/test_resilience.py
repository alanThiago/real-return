import pytest
import requests

from pipeline.ingestion.resilience import (
    should_simulate_failure,
    should_use_sample,
)


def http_error(status_code: int) -> requests.HTTPError:
    response = requests.Response()
    response.status_code = status_code
    return requests.HTTPError(response=response)


@pytest.mark.parametrize(
    "error",
    [
        requests.ConnectionError(),
        requests.Timeout(),
        http_error(500),
        http_error(503),
        http_error(429),
        http_error(418),
    ],
)
def test_should_use_sample_for_unavailability_on_last_attempt(error):
    assert should_use_sample(error, try_number=4, retries=3)


@pytest.mark.parametrize(
    "error",
    [requests.ConnectionError(), requests.Timeout(), http_error(500)],
)
def test_should_not_use_sample_before_last_attempt(error):
    assert not should_use_sample(error, try_number=3, retries=3)


@pytest.mark.parametrize("status_code", [400, 404])
def test_should_not_use_sample_for_client_errors(status_code):
    assert not should_use_sample(
        http_error(status_code), try_number=4, retries=3
    )


def test_should_not_simulate_failure_for_unselected_source():
    assert not should_simulate_failure("bcb_usd_brl", {"binance_btcusdt"}, 0, 1)


@pytest.mark.parametrize("try_number", [1, 2, 3, 4])
def test_should_always_simulate_when_attempt_limit_is_zero(try_number):
    assert should_simulate_failure("binance_btcusdt", {"binance_btcusdt"}, 0, try_number)


@pytest.mark.parametrize(
    ("try_number", "expected"), [(1, True), (2, True), (3, False)]
)
def test_should_simulate_only_configured_attempt_count(try_number, expected):
    assert (
        should_simulate_failure(
            "binance_btcusdt", {"binance_btcusdt"}, 2, try_number
        )
        is expected
    )
