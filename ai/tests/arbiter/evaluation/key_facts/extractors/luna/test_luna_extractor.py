import pytest

from arbiter.evaluation.key_facts.extractors.luna.luna_extractor import (INSTRUCTIONS_HASH, SYSTEM, VERDICT_SCHEMA,
                                                                         LunaExtractor, read_verdict)
from arbiter.evaluation.key_facts.fact_reading import (READING_RULE, VERDICT_MEANINGS, FactInAnswer, FactReading,
                                                       Verdict)
from arbiter.generation.completion import Price, Usage
from tests.arbiter.evaluation.key_facts.extractors.api_replies import RecordingApi
from tests.arbiter.evaluation.key_facts.fakes import ANSWER, QUESTION

PRICE = Price(input_per_million=0.10, output_per_million=0.50)
FACT = FactInAnswer(QUESTION, ANSWER, "Your opponent takes 2 damage.")
REPLY = {"model": "gpt-6-luna", "choices": [{"message": {"content": '{"verdict":"states"}'}}],
         "usage": {"prompt_tokens": 420, "completion_tokens": 60, "total_tokens": 480}}


def build_luna(api: RecordingApi | None = None) -> LunaExtractor:
    return LunaExtractor("luna-6", "gpt-6-luna", "low", PRICE, http=api.client if api is not None else None)


def test_asks_its_model_for_one_verdict_on_the_fact_in_the_answer():
    api = RecordingApi(REPLY, "https://api.openai.com/v1")

    build_luna(api).ask_model(FACT)

    assert api.paths == ["/v1/chat/completions"]
    assert api.bodies == [{
        "model": "gpt-6-luna",
        "messages": [{"role": "system", "content": SYSTEM},
                     {"role": "user", "content": f"<question>{QUESTION}</question>\n\n<answer>{ANSWER}</answer>\n\n"
                                                 f"<fact>Your opponent takes 2 damage.</fact>"}],
        "reasoning_effort": "low",
        "response_format": {"type": "json_schema",
                            "json_schema": {"name": "verdict", "strict": True, "schema": VERDICT_SCHEMA}},
    }]


def test_tells_its_model_what_each_verdict_means_and_how_to_read():
    for verdict in Verdict:
        assert f"- {verdict.value}: {VERDICT_MEANINGS[verdict]}" in SYSTEM
    assert READING_RULE in SYSTEM
    assert VERDICT_SCHEMA["properties"]["verdict"]["enum"] == ["states", "contradicts", "not_mentioned"]


def test_reads_the_verdict_the_model_that_answered_and_the_tokens():
    reading = build_luna(RecordingApi(REPLY, "https://api.openai.com/v1")).ask_model(FACT)

    assert reading == FactReading(Verdict.STATES, None, "gpt-6-luna", Usage(420, 60), reading.seconds)


def test_refuses_a_reply_that_holds_no_verdict():
    with pytest.raises(ValueError, match="no verdict"):
        read_verdict('{"verdict": "stated"}')
    with pytest.raises(ValueError, match="no verdict"):
        read_verdict("The answer states it.")


def test_needs_its_key_only_to_call_its_model(monkeypatch):
    monkeypatch.delenv("LUNA_API_KEY", raising=False)
    luna = build_luna()

    with pytest.raises(SystemExit, match="LUNA_API_KEY"):
        luna.ask_model(FACT)


def test_names_its_model_effort_instructions_and_price():
    luna = build_luna()

    assert luna.description == "Luna (gpt-6-luna, reasoning effort low), with structured outputs"
    assert luna.settings == {"model": "gpt-6-luna", "reasoning_effort": "low", "instructions": INSTRUCTIONS_HASH}
    assert luna.price == PRICE
