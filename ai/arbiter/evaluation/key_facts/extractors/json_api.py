"""A JSON request to a model's API, tried again while the API is busy."""

import time
from dataclasses import dataclass

import httpx

RETRIES = 4
"""How many more tries a busy API gets, a 429 or a 5xx, waiting 1, 2, 4 then 8 seconds."""


class ModelApiError(RuntimeError):
    """The model's API refused a request: a wrong setting, a key or a quota, which another try would not fix."""


@dataclass(frozen=True)
class ApiReply:
    data: dict
    """The reply's JSON body."""
    seconds: float
    """How long the request that got the reply took: the tries a busy API refused, and the waits, are left out."""


@dataclass(frozen=True)
class TimedResponse:
    response: httpx.Response
    seconds: float


def post_json(http: httpx.Client, path: str, body: dict, backoff: float = 1.0) -> ApiReply:
    """The API's reply to `body` at `path`, under the client's base URL."""
    sent = send_request(http, path, body)
    for attempt in range(RETRIES):
        if not is_busy(sent.response):
            break
        time.sleep(backoff * 2 ** attempt)
        sent = send_request(http, path, body)
    if sent.response.is_error:
        raise ModelApiError(f"The model's API answered {sent.response.status_code}: {sent.response.text[:500]}")
    return ApiReply(sent.response.json(), sent.seconds)


def send_request(http: httpx.Client, path: str, body: dict) -> TimedResponse:
    """The API's response to one request, and how long it took."""
    start = time.perf_counter()
    response = http.post(path, json=body)
    return TimedResponse(response, time.perf_counter() - start)


def is_busy(response: httpx.Response) -> bool:
    """A refusal another try may not get: too many requests, or the server's own error."""
    return response.status_code == 429 or response.status_code >= 500
