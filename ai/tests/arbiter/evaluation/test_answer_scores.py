import pytest

from arbiter.arbiter import Reply
from arbiter.evaluation.answer_scores import (AnswerResult, KeyFactResult, list_metric_descriptions, list_verdicts,
                                              report_answers, score_answer, score_group)
from arbiter.evaluation.key_facts.fact_reading import FactReading, Verdict
from arbiter.generation import Generation
from arbiter.generation.completion import Price, Usage
from arbiter.generation.prompt import ContextChunk
from tests.arbiter.evaluation.answer_key_examples import ASH_WARDEN, RAMPAGE, answer_citing

PRICE = Price(input_per_million=0.10, output_per_million=0.50)


def build_result(category: str, metric_values: dict[str, float | None], usage: Usage = Usage(1000, 200),
                 cost_dollars: float = 0.0002, seconds: float = 2.0) -> AnswerResult:
    return AnswerResult(question_id="q", category=category, context_ids=[], answer=None, format_failures=[],
                        key_facts=None, metric_values=metric_values, usage=usage, cost_dollars=cost_dollars,
                        seconds=seconds)


def values(valid: float, answered: float | None, refused: float | None, recall: float | None,
           precision: float | None, order: float | None, stated: float | None = None, correct: float | None = None,
           no_contradiction: float | None = None) -> dict[str, float | None]:
    return {"valid_answer": valid, "answered": answered, "correct_refusal": refused, "citation_recall": recall,
            "citation_precision": precision, "step_order": order, "key_facts_stated": stated,
            "correct_answer": correct, "no_contradiction": no_contradiction}


def read_as(*verdicts: Verdict) -> list[KeyFactResult]:
    """Ash Warden's key facts, in the engine's order, each read with the verdict given."""
    key_facts = []
    for index, verdict in enumerate(verdicts):
        reading = FactReading(verdict, None, "gpt-6-luna", Usage(400, 60), 1.1)
        key_facts.append(KeyFactResult(ASH_WARDEN.key_facts[index], reading, 0.00007))
    return key_facts


def test_scores_a_reply_with_every_metric_and_keeps_what_the_arbiter_read_answered_and_spent():
    context = [ContextChunk("8.2", "rule", "…"), ContextChunk("neutral.tempest", "card", "…")]
    answer = answer_citing("8.2", "8.5", "neutral.tempest")
    reply = Reply(ASH_WARDEN.question, context, Generation(answer, ["stopped on end_turn: …"], Usage(1600, 600), 4.2))
    key_facts = read_as(Verdict.STATES, Verdict.STATES, Verdict.NOT_MENTIONED, Verdict.STATES)

    result = score_answer(ASH_WARDEN, reply, PRICE, key_facts)

    assert result.question_id == ASH_WARDEN.question_id
    assert result.category == "interaction"
    assert result.context_ids == ["8.2", "neutral.tempest"]
    assert result.answer == answer
    assert result.format_failures == ["stopped on end_turn: …"]
    assert result.key_facts == key_facts
    assert result.metric_values == values(1.0, 1.0, None, 2 / 7, 1.0, 0.0, 3 / 4, 0.0, 1.0)
    assert result.cost_dollars == PRICE.cost_of(Usage(1600, 600)), "the Arbiter's cost, not the extractor's"
    assert result.seconds == 4.2


def test_scores_the_key_facts_of_a_question_with_no_answer_at_their_worst():
    reply = Reply(ASH_WARDEN.question, [], Generation(None, ["…", "…"], Usage(0, 0), 0.0))

    result = score_answer(ASH_WARDEN, reply, PRICE, None)

    assert result.key_facts is None
    assert result.metric_values["key_facts_stated"] == 0.0
    assert result.metric_values["correct_answer"] == 0.0
    assert result.metric_values["no_contradiction"] == 0.0, "no answer is no better than a contradiction"


def test_lists_the_verdict_on_each_key_fact_in_the_same_order():
    assert list_verdicts(read_as(Verdict.STATES, Verdict.CONTRADICTS)) == [Verdict.STATES, Verdict.CONTRADICTS]
    assert list_verdicts(None) is None


def test_averages_each_metric_over_the_questions_it_applies_to_and_counts_them():
    results = [build_result("interaction", values(1.0, 1.0, None, 0.5, 1.0, 0.5, 0.75, 0.0, 0.0)),
               build_result("factual", values(1.0, 0.0, None, 1.0, 0.5, None, 1.0, 1.0, 1.0)),
               build_result("unanswerable", values(1.0, None, 0.0, None, None, None))]

    scores = score_group(results)

    assert scores.question_count == 3
    assert scores.metric_means == {"valid_answer": 1.0, "answered": 0.5, "correct_refusal": 0.0,
                                   "citation_recall": 0.75, "citation_precision": 0.75, "step_order": 0.5,
                                   "key_facts_stated": 0.875, "correct_answer": 0.5, "no_contradiction": 0.5}
    assert scores.metric_counts == {"valid_answer": 3, "answered": 2, "correct_refusal": 1, "citation_recall": 2,
                                    "citation_precision": 2, "step_order": 1, "key_facts_stated": 2,
                                    "correct_answer": 2, "no_contradiction": 2}


def test_gives_no_mean_to_a_metric_that_applies_to_no_question_of_the_group():
    scores = score_group([build_result("unanswerable", values(1.0, None, 1.0, None, None, None))])

    assert scores.metric_means["citation_recall"] is None
    assert scores.metric_counts["citation_recall"] == 0
    assert scores.metric_means["key_facts_stated"] is None


def test_averages_the_tokens_and_the_cost_and_reads_the_latency_from_each_question_s_time():
    results = [build_result("factual", values(1.0, 1.0, None, 1.0, 1.0, None), Usage(1000, 100), 0.0001, 1.0),
               build_result("factual", values(1.0, 1.0, None, 1.0, 1.0, None), Usage(3000, 300), 0.0003, 3.0)]

    scores = score_group(results)

    assert scores.mean_input_tokens == 2000
    assert scores.mean_output_tokens == 200
    assert scores.mean_cost_dollars == pytest.approx(0.0002)
    assert scores.latency_p50_seconds == 1.0
    assert scores.latency_p95_seconds == 3.0


def test_reports_all_the_questions_then_each_category_by_name():
    reply = Reply(RAMPAGE.question, [], Generation(answer_citing(answerable=False), [], Usage(500, 50), 1.0))
    no_answer = Reply(ASH_WARDEN.question, [], Generation(None, [], Usage(0, 0), 0.0))
    results = [score_answer(ASH_WARDEN, no_answer, PRICE, None), score_answer(RAMPAGE, reply, PRICE, [])]

    report = report_answers(results)

    assert report.overall.question_count == 2
    assert list(report.by_category) == ["interaction", "unanswerable"]
    assert report.questions == results


def test_describes_each_metric_then_how_many_questions_it_scored_then_the_values_of_a_group():
    paths = []
    for description in list_metric_descriptions():
        paths.append(description.path)

    assert paths[:9] == ["mean_valid_answer", "mean_answered", "mean_correct_refusal", "mean_citation_recall",
                         "mean_citation_precision", "mean_step_order", "mean_key_facts_stated", "mean_correct_answer",
                         "mean_no_contradiction"]
    assert paths[9:18] == ["scored_valid_answer", "scored_answered", "scored_correct_refusal",
                           "scored_citation_recall", "scored_citation_precision", "scored_step_order",
                           "scored_key_facts_stated", "scored_correct_answer", "scored_no_contradiction"]
    assert paths[18:] == ["question_count", "mean_input_tokens", "mean_output_tokens", "mean_cost_dollars",
                          "latency_p50_seconds", "latency_p95_seconds"]
