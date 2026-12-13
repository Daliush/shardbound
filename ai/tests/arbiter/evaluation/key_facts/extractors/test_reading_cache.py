from arbiter.evaluation.key_facts.extractors.reading_cache import ReadingCache
from arbiter.evaluation.key_facts.fact_reading import FactInAnswer, FactReading, Verdict
from arbiter.generation.completion import Usage
from tests.arbiter.evaluation.key_facts.fakes import ANSWER, QUESTION

SETTINGS = {"model": "jev-latest", "instructions": "a1b2c3d4e5f6"}
FACT = FactInAnswer(QUESTION, ANSWER, "Ash Warden is destroyed.")
READING = FactReading(Verdict.STATES, 0.98, "jev-1.14.0", Usage(368, 45), 0.4)


def test_finds_the_reading_it_saved_with_the_model_that_answered_and_the_time_it_took(tmp_path):
    ReadingCache(tmp_path).save_reading(SETTINGS, FACT, READING)

    assert ReadingCache(tmp_path).find_reading(SETTINGS, FACT) == READING


def test_finds_nothing_for_another_fact_answer_question_or_setting(tmp_path):
    cache = ReadingCache(tmp_path)
    cache.save_reading(SETTINGS, FACT, READING)

    assert cache.find_reading(SETTINGS, FactInAnswer(QUESTION, ANSWER, "You draw a card.")) is None
    assert cache.find_reading(SETTINGS, FactInAnswer(QUESTION, "Tempest destroys every unit.", FACT.fact)) is None
    assert cache.find_reading(SETTINGS, FactInAnswer("What does Tempest do?", ANSWER, FACT.fact)) is None
    assert cache.find_reading({**SETTINGS, "model": "jev-preview"}, FACT) is None
