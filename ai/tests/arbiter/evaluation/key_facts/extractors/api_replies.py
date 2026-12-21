import json

import httpx


class RecordingApi:
    """Answers every request with one JSON reply, and keeps the requests' paths and bodies: a model's API, in
    tests."""

    def __init__(self, reply: dict, base_url: str) -> None:
        self._reply = reply
        self.paths: list[str] = []
        self.bodies: list[dict] = []
        self.client = httpx.Client(base_url=base_url, transport=httpx.MockTransport(self._answer))

    def _answer(self, request: httpx.Request) -> httpx.Response:
        self.paths.append(request.url.path)
        self.bodies.append(json.loads(request.content))
        return httpx.Response(200, json=self._reply)
