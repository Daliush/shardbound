import pytest

from arbiter.evaluation.key_facts.extractors.jev.jev_extractor import CRITERIA, INSTRUCTIONS_HASH, TASK, JevExtractor
from arbiter.evaluation.key_facts.fact_reading import (READING_RULE, VERDICT_MEANINGS, FactInAnswer, FactReading,
                                                       Verdict)
from arbiter.generation.completion import Price, Usage
from tests.arbiter.evaluation.key_facts.extractors.api_replies import RecordingApi
from tests.arbiter.evaluation.key_facts.fakes import ANSWER, QUESTION

PRICE = Price(input_per_million=0.042, output_per_million=0.0)
FACT = FactInAnswer(QUESTION, ANSWER, "Your opponent takes 2 damage.")
REPLY = {"model": "jev-1.14.0",
         "answers": {"verdict": {"type": "choice", "choice": "contradicts", "confidence": 0.87,
                                 "probabilities": {"states": 0.05, "contradicts": 0.9, "not_mentioned": 0.05}}},
         "usage": {"input_tokens": 368, "output_tokens": 45}}


def build_jev(api: RecordingApi | None = None) -> JevExtractor:
    return JevExtractor("jev", "jev-latest", PRICE, http=api.client if api is not None else None)


def test_asks_one_choice_between_the_verdicts_with_the_answer_as_the_state_and_the_fact_in_the_instructions():
    api = RecordingApi(REPLY, "https://api.typesafe.ai/v1")

    build_jev(api).ask_model(FACT)

    assert api.paths == ["/v1/systemone"]
    assert api.bodies == [{
        "model": "jev-latest",
        "state": {"question": QUESTION, "answer": ANSWER},
        "questions": {"verdict": {"type": "choice",
                                  "instructions": {"task": TASK, "fact": "Your opponent takes 2 damage."},
                                  "criteria": CRITERIA}},
    }]


def test_gives_each_verdict_its_meaning_as_an_option_and_tells_how_to_read():
    assert list(CRITERIA) == ["states", "contradicts", "not_mentioned"]
    for verdict in Verdict:
        assert CRITERIA[verdict.value] == VERDICT_MEANINGS[verdict]
    assert TASK.endswith(READING_RULE)


def test_reads_the_choice_how_sure_jev_is_the_version_that_answered_and_the_tokens():
    reading = build_jev(RecordingApi(REPLY, "https://api.typesafe.ai/v1")).ask_model(FACT)

    assert reading == FactReading(Verdict.CONTRADICTS, 0.87, "jev-1.14.0", Usage(368, 45), reading.seconds)


def test_needs_its_key_only_to_call_its_model(monkeypatch):
    monkeypatch.delenv("JEV_KEY", raising=False)
    jev = build_jev()

    with pytest.raises(SystemExit, match="JEV_KEY"):
        jev.ask_model(FACT)


def test_names_its_model_instructions_and_price():
    jev = build_jev()

    assert jev.description == "Jev (jev-latest), a choice between the three verdicts"
    assert jev.settings == {"model": "jev-latest", "instructions": INSTRUCTIONS_HASH}
    assert jev.price == PRICE
