import pytest

from arbiter.evaluation.key_fact_metrics import KEY_FACT_METRICS, CorrectAnswer, KeyFactsStated, NoContradiction
from arbiter.evaluation.key_facts.fact_reading import Verdict
from tests.arbiter.evaluation.answer_key_examples import BINDING_THREAD, CINDERLING, RAMPAGE

STATES = Verdict.STATES
NOT_MENTIONED = Verdict.NOT_MENTIONED
CONTRADICTS = Verdict.CONTRADICTS
ALL_BUT_THE_GRAVEYARD = [STATES, STATES, NOT_MENTIONED, STATES, STATES, STATES, STATES]
"""Cinderling's seven key facts, the third, "Tempest goes to your graveyard.", left out: how v2 dev's answers read."""


def test_key_facts_stated_is_the_share_of_the_question_s_facts_the_answer_states():
    assert KeyFactsStated().score(CINDERLING, ALL_BUT_THE_GRAVEYARD) == 6 / 7
    assert KeyFactsStated().score(BINDING_THREAD, [STATES]) == 1.0


def test_key_facts_stated_counts_a_contradicted_fact_as_not_stated():
    assert KeyFactsStated().score(CINDERLING, [CONTRADICTS, *ALL_BUT_THE_GRAVEYARD[1:]]) == 5 / 7


def test_correct_answer_needs_every_key_fact_stated():
    assert CorrectAnswer().score(BINDING_THREAD, [STATES]) == 1.0
    assert CorrectAnswer().score(CINDERLING, ALL_BUT_THE_GRAVEYARD) == 0.0, "one minor fact missing makes it wrong"


def test_no_contradiction_fails_an_answer_that_contradicts_one_key_fact_or_more():
    assert NoContradiction().score(BINDING_THREAD, [CONTRADICTS]) == 0.0
    assert NoContradiction().score(CINDERLING, ALL_BUT_THE_GRAVEYARD) == 1.0, "a fact left out is no contradiction"


@pytest.mark.parametrize("metric", KEY_FACT_METRICS, ids=lambda metric: metric.key)
def test_every_metric_gives_its_worst_value_0_to_a_question_with_no_answer_to_read(metric):
    assert metric.score(CINDERLING, None) == 0.0


@pytest.mark.parametrize("metric", KEY_FACT_METRICS, ids=lambda metric: metric.key)
def test_every_metric_leaves_out_a_question_with_no_key_fact(metric):
    assert metric.score(RAMPAGE, []) is None
    assert metric.score(RAMPAGE, None) is None


@pytest.mark.parametrize("metric", KEY_FACT_METRICS, ids=lambda metric: metric.key)
def test_every_metric_says_what_it_does_how_and_what_it_represents(metric):
    assert metric.description.path == f"mean_{metric.key}"
    assert metric.description.what.strip()
    assert metric.description.how.strip()
    assert metric.description.represents.strip()


def test_lists_every_metric_once_in_the_order_a_report_shows_them():
    keys = []
    for metric in KEY_FACT_METRICS:
        keys.append(metric.key)

    assert keys == ["key_facts_stated", "correct_answer", "no_contradiction"]
