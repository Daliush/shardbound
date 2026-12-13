"""Jev, TypeSafe's decision model, through its API: it answers typed questions instead of writing text, here a choice
between the three verdicts, with how sure it is."""

import hashlib
import json
import os

import httpx

from arbiter.evaluation.key_facts.extractors import KeyFactExtractor
from arbiter.evaluation.key_facts.extractors.json_api import post_json
from arbiter.evaluation.key_facts.extractors.reading_cache import ReadingCache
from arbiter.evaluation.key_facts.fact_reading import (READING_RULE, VERDICT_MEANINGS, FactInAnswer, FactReading,
                                                       Verdict)
from arbiter.generation.completion import Price, Usage

BASE_URL = "https://api.typesafe.ai/v1"
KEY_VARIABLE = "JEV_KEY"

TASK = f"Does the answer state the fact, contradict it, or not mention it? {READING_RULE}"


def describe_verdicts() -> dict[str, str]:
    """The options of the choice, each verdict with what it means: Jev reads both."""
    criteria = {}
    for verdict in Verdict:
        criteria[verdict.value] = VERDICT_MEANINGS[verdict]
    return criteria


CRITERIA = describe_verdicts()

INSTRUCTIONS_HASH = hashlib.sha256(json.dumps([TASK, CRITERIA]).encode("utf-8")).hexdigest()[:12]
"""The task and the options in a few characters: changing them is another setting."""


class JevExtractor(KeyFactExtractor):
    """A Jev model and its price. Its API names no fixed version: `jev-latest` moves, and each reading keeps the
    version that answered."""

    def __init__(self, name: str, model: str, price: Price, cache: ReadingCache | None = None,
                 http: httpx.Client | None = None) -> None:
        super().__init__(name, cache)
        self._model = model
        self._price = price
        self._http = http

    @property
    def description(self) -> str:
        return f"Jev ({self._model}), a choice between the three verdicts"

    @property
    def settings(self) -> dict[str, str | int]:
        return {"model": self._model, "instructions": INSTRUCTIONS_HASH}

    @property
    def price(self) -> Price:
        return self._price

    def ask_model(self, fact: FactInAnswer) -> FactReading:
        body = {"model": self._model,
                "state": {"question": fact.question, "answer": fact.answer},
                "questions": {"verdict": {"type": "choice", "instructions": {"task": TASK, "fact": fact.fact},
                                          "criteria": CRITERIA}}}
        reply = post_json(self._connect(), "/systemone", body)
        choice = reply.data["answers"]["verdict"]
        usage = reply.data["usage"]
        return FactReading(Verdict(choice["choice"]), choice["confidence"], reply.data["model"],
                           Usage(usage["input_tokens"], usage["output_tokens"]), reply.seconds)

    def _connect(self) -> httpx.Client:
        """The API's client, built on the first call: building the extractor needs no key."""
        if self._http is None:
            key = os.environ.get(KEY_VARIABLE)
            if not key:
                raise SystemExit(f"Set {KEY_VARIABLE} to call Jev.")
            self._http = httpx.Client(base_url=BASE_URL, timeout=60, headers={"Authorization": f"Bearer {key}"})
        return self._http
