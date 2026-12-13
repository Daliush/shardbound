import json
from dataclasses import replace
from datetime import datetime, timezone

import pytest

from arbiter.evaluation.key_facts.extractor_evaluation_json import (convert_evaluation_to_json, convert_scores,
                                                                    name_evaluation)
from arbiter.evaluation.key_facts.extractor_evaluation_repository import ExtractorEvaluationRepositoryFile
from arbiter.evaluation.key_facts.extractor_evaluation_service import evaluate_run, find_finished_labels
from arbiter.evaluation.key_facts.extractor_scores import list_metric_descriptions
from arbiter.evaluation.key_facts.fact_reading import VERDICT_MEANINGS, Verdict
from arbiter.evaluation.key_facts.report_table import format_report_table
from arbiter.evaluation.key_facts.runs import ExtractorEvaluation
from tests.arbiter.evaluation.key_facts.fakes import (SCRIPTED_PRICE, KeyFactLabelRepositoryInMemory,
                                                      ScriptedExtractor, build_labels)

EVALUATED_AT = datetime(2026, 12, 12, 18, 4, 11, tzinfo=timezone.utc)
COST_OF_A_READING = 0.00035
"""300 tokens in and 10 out, at $1 and $5 a million."""


def build_evaluation() -> ExtractorEvaluation:
    """Three facts labeled stated, stated and not mentioned, read as stated, contradicted and stated."""
    labels = build_labels(Verdict.STATES, Verdict.STATES, None, Verdict.NOT_MENTIONED)
    extractor = ScriptedExtractor([Verdict.STATES, Verdict.CONTRADICTS, Verdict.STATES])
    run = evaluate_run(extractor, labels.list_labeled_facts())
    return ExtractorEvaluation(version="v2", split="dev", evaluated_at=EVALUATED_AT, code_commit="44fb223",
                               description="Step 10: the extractors against the hand labels",
                               answers_evaluation=labels.answers_evaluation, answers_layers=labels.layers,
                               metrics=list_metric_descriptions(), runs=[run])


def test_reads_only_the_facts_that_have_a_verdict_and_compares_each_reading_with_its_label():
    extractor = ScriptedExtractor([Verdict.STATES, Verdict.CONTRADICTS, Verdict.STATES])
    labels = build_labels(Verdict.STATES, Verdict.STATES, None, Verdict.NOT_MENTIONED)

    run = evaluate_run(extractor, labels.list_labeled_facts())

    read_facts = []
    for fact in extractor.facts:
        read_facts.append(fact.fact)
    assert read_facts == ["Ash Warden is destroyed.", "Cinder Bite echoes at 50%.", "You draw a card."]
    overall = run.report.overall
    assert overall.fact_count == 3
    assert overall.metric_means == {"agreement": 1 / 3, "states_precision": 1 / 2, "states_recall": 1 / 2}
    assert overall.metric_counts == {"agreement": 3, "states_precision": 2, "states_recall": 2}
    assert overall.mean_cost_dollars == pytest.approx(COST_OF_A_READING)
    assert overall.latency_p50_seconds == 0.5
    assert list(run.report.by_category) == ["interaction"]


def test_names_the_run_by_its_extractor_with_its_settings_and_price():
    run = evaluate_run(ScriptedExtractor([Verdict.STATES]), build_labels(Verdict.STATES).list_labeled_facts())

    assert (run.extractor, run.description, run.settings, run.price) == ("scripted", "scripted verdicts",
                                                                         {"model": "scripted"}, SCRIPTED_PRICE)


def test_reads_no_labels_before_they_are_written_all_given_and_committed():
    with pytest.raises(LookupError, match="No labels"):
        find_finished_labels(KeyFactLabelRepositoryInMemory(), "v2", "dev")
    with pytest.raises(LookupError, match="1 facts of v2 dev have no verdict yet"):
        find_finished_labels(KeyFactLabelRepositoryInMemory(build_labels(Verdict.STATES, None)), "v2", "dev")
    with pytest.raises(LookupError, match="Commit the labels"):
        find_finished_labels(KeyFactLabelRepositoryInMemory(build_labels(Verdict.STATES), committed=False), "v2",
                             "dev")


def test_reads_no_labels_given_under_other_meanings_than_the_extractors_are_told():
    labels = replace(build_labels(Verdict.STATES),
                     verdict_meanings={**VERDICT_MEANINGS, Verdict.STATES: "The answer hints at the fact."})

    with pytest.raises(ValueError, match="other meanings"):
        find_finished_labels(KeyFactLabelRepositoryInMemory(labels), "v2", "dev")


def test_reads_labels_every_fact_of_which_has_a_verdict():
    labels = build_labels(Verdict.STATES, Verdict.NOT_MENTIONED)

    assert find_finished_labels(KeyFactLabelRepositoryInMemory(labels), "v2", "dev") == labels


def test_writes_the_labels_source_then_each_run_with_its_scores_and_its_facts():
    document = json.loads(convert_evaluation_to_json(build_evaluation()))

    assert list(document) == ["dataset", "evaluated_at", "code", "description", "labels", "metrics", "runs"]
    assert document["labels"] == {"answers_evaluation": "v2/dev/2026-11-13T14-09-51Z.json",
                                  "layers": {"retriever": "rrf-bm25-dense", "expand": "refs", "rerank": "minilm-l6",
                                             "context": "top10-plus-named-cards-refs", "answer": "claude-haiku-5.5"}}
    run = document["runs"][0]
    assert list(run) == ["extractor", "description", "settings", "price", "models", "scores", "facts"]
    assert run["models"] == {"scripted-1": 3}
    fact = run["facts"][1]
    assert fact.pop("cost_dollars") == pytest.approx(COST_OF_A_READING)
    assert fact == {"question_id": "echo/ember.ash-warden/neutral.tempest", "category": "interaction",
                    "fact": "Cinder Bite echoes at 50%.", "label": "states", "verdict": "contradicts",
                    "confidence": 0.9, "model": "scripted-1", "agreement": 0.0, "states_precision": None,
                    "states_recall": 0.0, "input_tokens": 300, "output_tokens": 10, "seconds": 0.5}


def test_describes_every_value_of_a_group_s_scores():
    described = set()
    for description in list_metric_descriptions():
        described.add(description.path)

    assert set(convert_scores(build_evaluation().runs[0].report.overall)) == described


def test_saves_each_evaluation_as_a_new_file_beside_the_answers(tmp_path):
    saved = ExtractorEvaluationRepositoryFile(tmp_path).save_evaluation(build_evaluation())

    file = tmp_path / "evals" / "extractors" / "v2" / "dev" / "2026-12-12T18-04-11Z.json"
    assert saved == str(file)
    assert name_evaluation(build_evaluation()) == "v2/dev/2026-12-12T18-04-11Z.json"
    assert json.loads(file.read_text(encoding="utf-8"))["code"] == "44fb223"


def test_prints_one_row_for_all_the_facts_then_one_per_category():
    lines = format_report_table(build_evaluation().runs[0].report).splitlines()

    assert lines[0] == ("| Questions | Facts | Agreement | Precision of \"states\" | Recall of \"states\" | Tokens in "
                        "| Tokens out | Cost | Latency p50 |")
    assert lines[2] == "| all | 3 | 33.3% (3) | 50.0% (2) | 50.0% (2) | 300 | 10 | $0.000350 | 0.50 s |"
    assert lines[3].startswith("| interaction | 3 |")
