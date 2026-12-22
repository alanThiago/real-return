import requests

from pipeline.clients.errors import InvalidJsonResponse


def is_unavailability(error: BaseException) -> bool:
    if isinstance(
        error,
        (requests.ConnectionError, requests.Timeout, InvalidJsonResponse),
    ):
        return True
    if isinstance(error, requests.HTTPError) and error.response is not None:
        status_code = error.response.status_code
        return status_code in {418, 429} or status_code >= 500
    return False


def should_use_sample(
    error: BaseException, try_number: int, retries: int
) -> bool:
    return is_unavailability(error) and try_number > retries


def should_simulate_failure(
    source_name: str,
    simulated_sources: set[str],
    simulated_attempts: int,
    try_number: int,
) -> bool:
    return source_name in simulated_sources and (
        simulated_attempts == 0 or try_number <= simulated_attempts
    )
