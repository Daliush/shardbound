import json
from dataclasses import replace
from datetime import datetime, timezone

import pytest

from arbiter.evaluation.answer_evaluation_repository import AnswerEvaluationRepositoryFile
from arbiter.evaluation.answer_scores import (AnswerReport, AnswerResult, AnswerScores, KeyFactResult,
                                              list_metric_descriptions, report_answers)
from arbiter.evaluation.evaluation_json import (convert_evaluation_to_json, convert_scores, find_recorded_answers,
                                               name_evaluation)
from arbiter.evaluation.key_facts.fact_reading import FactReading, Verdict
from arbiter.evaluation.runs import AnswerEvaluation, AnswerRun, GradingExtractor
from arbiter.generation.completion import Price, Usage
from rag.evaluation.runs import Layers
from tests.arbiter.evaluation.answer_key_examples import answer_citing

EVALUATED_AT = datetime(2026, 11, 8, 10, 42, 7, tzinfo=timezone.utc)
LAYERS = Layers(retriever="rrf-bm25-dense", expand="refs", rerank="minilm-l6", context="top10-plus-named-cards",
                answer="claude-haiku-5.5")
EXTRACTOR = GradingExtractor("luna-6", "Luna (gpt-6-luna, reasoning effort low), with structured outputs",
                             {"model": "gpt-6-luna", "reasoning_effort": "low", "instructions": "1f0c2a9e4b7d"},
                             Price(0.10, 0.50))
KEY_FACT = KeyFactResult("Each player starts with 20 HP.",
                         FactReading(Verdict.STATES, None, "gpt-6-luna", Usage(400, 60), 1.1), 0.00007)


def build_result(answered: bool) -> AnswerResult:
    return AnswerResult(question_id="rule/2.2", category="simple-rule", context_ids=["2.2", "2.1"],
                        answer=answer_citing("2.2") if answered else None,
                        format_failures=[] if answered else ["stopped on refusal: …", "stopped on refusal: …"],
                        key_facts=[KEY_FACT] if answered else None,
                        metric_values={"valid_answer": 1.0 if answered else 0.0,
                                       "answered": 1.0 if answered else 0.0, "correct_refusal": None,
                                       "citation_recall": 1.0 if answered else 0.0,
                                       "citation_precision": 1.0 if answered else None, "step_order": None,
                                       "key_facts_stated": 1.0 if answered else 0.0,
                                       "correct_answer": 1.0 if answered else 0.0,
                                       "no_contradiction": 1.0 if answered else 0.0},
                        usage=Usage(1600, 600), cost_dollars=0.00046, seconds=4.2)


def build_evaluation() -> AnswerEvaluation:
    report = report_answers([build_result(True), build_result(False)])
    run = AnswerRun(LAYERS, "what answers", {"model": "claude-haiku-5-5", "effort": "medium"}, Price(0.10, 0.50),
                    EXTRACTOR, report)
    return AnswerEvaluation(version="v2", split="dev", evaluated_at=EVALUATED_AT, code_commit="45c56b9",
                            device="cpu, torch 2.14.1+cpu", description="Step 9: the first checks of the answers",
                            metrics=list_metric_descriptions(), runs=[run])


def test_writes_the_shape_of_a_retrieval_evaluation_with_the_layers_of_the_answer():
    document = json.loads(convert_evaluation_to_json(build_evaluation()))

    assert list(document) == ["dataset", "evaluated_at", "code", "device", "description", "metrics", "runs"]
    assert document["dataset"] == {"version": "v2", "split": "dev"}
    assert document["evaluated_at"] == "2026-11-08T10:42:07Z"
    assert document["device"] == "cpu, torch 2.14.1+cpu"
    run = document["runs"][0]
    assert run["layers"] == {"retriever": "rrf-bm25-dense", "expand": "refs", "rerank": "minilm-l6",
                             "context": "top10-plus-named-cards", "answer": "claude-haiku-5.5"}
    assert run["generator"] == {"settings": {"model": "claude-haiku-5-5", "effort": "medium"},
                                "price": {"input_per_million": 0.10, "output_per_million": 0.50}}
    assert run["extractor"] == {"name": "luna-6",
                                "description": "Luna (gpt-6-luna, reasoning effort low), with structured outputs",
                                "settings": {"model": "gpt-6-luna", "reasoning_effort": "low",
                                             "instructions": "1f0c2a9e4b7d"},
                                "price": {"input_per_million": 0.10, "output_per_million": 0.50}}
    assert list(run["scores"]) == ["overall", "by_category"]
    assert run["scores"]["overall"]["mean_citation_precision"] == 1.0
    assert run["scores"]["overall"]["scored_citation_precision"] == 1
    assert run["scores"]["overall"]["mean_step_order"] is None


def test_keeps_what_each_question_read_and_answered_and_each_key_fact_s_reading_null_without_an_answer():
    questions = json.loads(convert_evaluation_to_json(build_evaluation()))["runs"][0]["questions"]

    assert questions[0] == {"question_id": "rule/2.2", "category": "simple-rule", "context_ids": ["2.2", "2.1"],
                            "answer": {"answer": "…", "citations": ["2.2"], "answerable": True},
                            "format_failures": [],
                            "key_facts": [{"fact": "Each player starts with 20 HP.", "verdict": "states",
                                           "confidence": None, "model": "gpt-6-luna", "input_tokens": 400,
                                           "output_tokens": 60, "cost_dollars": 0.00007, "seconds": 1.1}],
                            "valid_answer": 1.0, "answered": 1.0, "correct_refusal": None, "citation_recall": 1.0,
                            "citation_precision": 1.0, "step_order": None, "key_facts_stated": 1.0,
                            "correct_answer": 1.0, "no_contradiction": 1.0, "input_tokens": 1600, "output_tokens": 600,
                            "cost_dollars": 0.00046, "seconds": 4.2}
    assert questions[1]["answer"] is None
    assert questions[1]["format_failures"] == ["stopped on refusal: …", "stopped on refusal: …"]
    assert questions[1]["key_facts"] is None


def test_describes_every_value_of_a_group_s_scores_for_the_benchmark_explorer():
    report: AnswerReport = build_evaluation().runs[0].report
    scores: AnswerScores = report.overall
    described = set()
    for description in list_metric_descriptions():
        described.add(description.path)

    assert set(convert_scores(scores)) == described


def test_names_an_evaluation_by_its_dataset_split_and_time():
    assert name_evaluation(build_evaluation()) == "v2/dev/2026-11-08T10-42-07Z.json"


def test_saves_each_evaluation_as_a_new_file_beside_the_retrieval_s_reports(tmp_path):
    saved = AnswerEvaluationRepositoryFile(tmp_path).save_evaluation(build_evaluation())

    file = tmp_path / "evals" / "answers" / "v2" / "dev" / "2026-11-08T10-42-07Z.json"
    assert saved == str(file)
    assert json.loads(file.read_text(encoding="utf-8"))["code"] == "45c56b9"


def test_finds_the_text_of_each_answer_a_run_recorded_and_leaves_out_a_question_with_no_answer():
    document = json.loads(convert_evaluation_to_json(build_evaluation()))

    assert find_recorded_answers(document, LAYERS) == {"rule/2.2": "…"}
    with pytest.raises(LookupError):
        find_recorded_answers(document, replace(LAYERS, context="top10-plus-named-cards-refs"))


def test_finds_the_newest_evaluation_of_a_split_and_reads_it_back_as_written(tmp_path):
    repository = AnswerEvaluationRepositoryFile(tmp_path)
    assert repository.find_newest_evaluation_name("v2", "dev") is None
    repository.save_evaluation(build_evaluation())
    repository.save_evaluation(replace(build_evaluation(), evaluated_at=datetime(2026, 11, 9, tzinfo=timezone.utc),
                                       code_commit="6173bc2"))

    name = repository.find_newest_evaluation_name("v2", "dev")

    assert name == "v2/dev/2026-11-09T00-00-00Z.json"
    assert repository.read_evaluation(name)["code"] == "6173bc2"
