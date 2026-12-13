"""Luna 6 through an OpenAI-compatible chat-completions API, with structured outputs: the API holds the reply to the
verdict's schema."""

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

BASE_URL_VARIABLE = "LUNA_BASE_URL"
KEY_VARIABLE = "LUNA_API_KEY"


def write_system_prompt() -> str:
    """The task, then what each verdict means, then how to read: the same for every fact."""
    lines = ["You check the answer a rules referee gave to a player's question about a card game. You get the "
             "question, the answer and one fact: say whether the answer states the fact, contradicts it or does not "
             "mention it."]
    for verdict in Verdict:
        lines.append(f"- {verdict.value}: {VERDICT_MEANINGS[verdict]}")
    lines.append("")
    lines.append(READING_RULE)
    return "\n".join(lines)


def write_verdict_schema() -> dict:
    """The JSON schema a reply must follow: one verdict, and nothing else."""
    verdicts = []
    for verdict in Verdict:
        verdicts.append(verdict.value)
    return {"type": "object", "properties": {"verdict": {"type": "string", "enum": verdicts}},
            "required": ["verdict"], "additionalProperties": False}


SYSTEM = write_system_prompt()

USER = """<question>{question}</question>

<answer>{answer}</answer>

<fact>{fact}</fact>"""

VERDICT_SCHEMA = write_verdict_schema()

INSTRUCTIONS_HASH = hashlib.sha256(json.dumps([SYSTEM, USER, VERDICT_SCHEMA]).encode("utf-8")).hexdigest()[:12]
"""The prompt and the schema in a few characters: changing them is another setting."""


class LunaExtractor(KeyFactExtractor):
    """A model of an OpenAI-compatible API, Luna 6 first, its reasoning effort, and its price."""

    def __init__(self, name: str, model: str, reasoning_effort: str, price: Price, cache: ReadingCache | None = None,
                 http: httpx.Client | None = None) -> None:
        super().__init__(name, cache)
        self._model = model
        self._reasoning_effort = reasoning_effort
        self._price = price
        self._http = http

    @property
    def description(self) -> str:
        return f"Luna ({self._model}, reasoning effort {self._reasoning_effort}), with structured outputs"

    @property
    def settings(self) -> dict[str, str | int]:
        return {"model": self._model, "reasoning_effort": self._reasoning_effort, "instructions": INSTRUCTIONS_HASH}

    @property
    def price(self) -> Price:
        return self._price

    def ask_model(self, fact: FactInAnswer) -> FactReading:
        user = USER.format(question=fact.question, answer=fact.answer, fact=fact.fact)
        body = {"model": self._model,
                "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}],
                "reasoning_effort": self._reasoning_effort,
                "response_format": {"type": "json_schema",
                                    "json_schema": {"name": "verdict", "strict": True, "schema": VERDICT_SCHEMA}}}
        reply = post_json(self._connect(), "/chat/completions", body)
        usage = reply.data["usage"]
        return FactReading(read_verdict(reply.data["choices"][0]["message"]["content"]), None, reply.data["model"],
                           Usage(usage["prompt_tokens"], usage["completion_tokens"]), reply.seconds)

    def _connect(self) -> httpx.Client:
        """The API's client, built on the first call: building the extractor needs no key."""
        if self._http is None:
            base_url = os.environ.get(BASE_URL_VARIABLE)
            key = os.environ.get(KEY_VARIABLE)
            if not base_url or not key:
                raise SystemExit(f"Set {BASE_URL_VARIABLE} and {KEY_VARIABLE} to call Luna.")
            self._http = httpx.Client(base_url=base_url.rstrip("/"), timeout=120,
                                      headers={"Authorization": f"Bearer {key}"})
        return self._http


def read_verdict(text: str) -> Verdict:
    """The verdict of a reply such as `{"verdict": "states"}`."""
    try:
        return Verdict(json.loads(text)["verdict"])
    except (ValueError, KeyError, TypeError) as error:
        raise ValueError(f"The reply holds no verdict: {text[:200]}") from error
