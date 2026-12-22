import requests


class InvalidJsonResponse(requests.RequestException):
    """A successful API response whose body is not valid JSON."""
