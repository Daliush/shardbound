import json

import httpx
import pytest

from arbiter.evaluation.key_facts.extractors.json_api import RETRIES, ModelApiError, post_json


class FakeApi:
    """Answers each request with the next status, the last one again once they run out, and keeps the bodies it
    received."""

    def __init__(self, *statuses: int) -> None:
        self._statuses = list(statuses)
        self.bodies: list[dict] = []
        self.client = httpx.Client(base_url="https://api.example.com/v1", transport=httpx.MockTransport(self._answer))

    def _answer(self, request: httpx.Request) -> httpx.Response:
        self.bodies.append(json.loads(request.content))
        status = self._statuses.pop(0) if len(self._statuses) > 1 else self._statuses[0]
        return httpx.Response(status, json={"status": status})


def test_posts_the_body_and_gives_the_reply_with_the_time_it_took():
    api = FakeApi(200)

    reply = post_json(api.client, "/systemone", {"model": "jev-latest"}, backoff=0)

    assert api.bodies == [{"model": "jev-latest"}]
    assert reply.data == {"status": 200}
    assert reply.seconds >= 0


def test_tries_again_while_the_api_is_busy():
    api = FakeApi(429, 503, 200)

    reply = post_json(api.client, "/systemone", {}, backoff=0)

    assert len(api.bodies) == 3
    assert reply.data == {"status": 200}


def test_stops_after_its_last_try_when_the_api_stays_busy():
    api = FakeApi(429)

    with pytest.raises(ModelApiError, match="429"):
        post_json(api.client, "/systemone", {}, backoff=0)
    assert len(api.bodies) == 1 + RETRIES


def test_does_not_try_again_a_request_the_api_refuses():
    api = FakeApi(401)

    with pytest.raises(ModelApiError, match="401"):
        post_json(api.client, "/systemone", {}, backoff=0)
    assert len(api.bodies) == 1
