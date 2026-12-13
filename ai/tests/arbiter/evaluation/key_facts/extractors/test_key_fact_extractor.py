from arbiter.evaluation.key_facts.extractors.reading_cache import ReadingCache
from arbiter.evaluation.key_facts.fact_reading import FactInAnswer, Verdict
from tests.arbiter.evaluation.key_facts.fakes import ANSWER, QUESTION, ScriptedExtractor

FACT = FactInAnswer(QUESTION, ANSWER, "Ash Warden is destroyed.")


def test_asks_its_model_for_each_fact_without_a_cache():
    extractor = ScriptedExtractor([Verdict.STATES, Verdict.STATES])

    extractor.read_fact(FACT)
    extractor.read_fact(FACT)

    assert len(extractor.facts) == 2


def test_reads_a_fact_once_then_finds_its_reading_in_the_cache(tmp_path):
    first = ScriptedExtractor([Verdict.STATES], ReadingCache(tmp_path))
    first.read_fact(FACT)
    again = ScriptedExtractor([], ReadingCache(tmp_path))

    reading = again.read_fact(FACT)

    assert again.facts == []
    assert reading.verdict == Verdict.STATES
    assert reading.seconds == 0.5, "the cache keeps how long the model took"


def test_asks_again_for_another_fact_of_the_same_answer(tmp_path):
    extractor = ScriptedExtractor([Verdict.STATES, Verdict.NOT_MENTIONED], ReadingCache(tmp_path))

    extractor.read_fact(FACT)
    reading = extractor.read_fact(FactInAnswer(QUESTION, ANSWER, "You draw a card."))

    assert reading.verdict == Verdict.NOT_MENTIONED
    assert len(extractor.facts) == 2
