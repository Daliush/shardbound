from dataclasses import asdict, replace

import pytest

from arbiter.evaluation.key_facts.fact_labels import FactLabel, LabeledAnswer
from arbiter.evaluation.key_facts.fact_reading import VERDICT_MEANINGS, Verdict
from arbiter.evaluation.key_facts.labeling_service import BASELINE_LAYERS, write_labels_to_fill
from dataset import jsonl
from tests.arbiter.evaluation.key_facts.fakes import (AnswerEvaluationRepositoryInMemory,
                                                      KeyFactLabelRepositoryInMemory, build_labels)

NEWEST = "v2/dev/2026-11-13T14-09-51Z.json"
ROWS = [
    {"id": "card/tide.brinesong/cost", "category": "factual", "question": "How much does Brinesong cost?",
     "key_facts": ["Brinesong costs 2 Shards."]},
    {"id": "unanswerable/keyword/rampage/1", "category": "unanswerable", "question": "What does Rampage do?",
     "key_facts": []},
    {"id": "rule/2.2", "category": "simple-rule", "question": "How many copies of a card can a deck hold?",
     "key_facts": ["A deck holds at most 2 copies of a card."]},
]


def record_run(layers, answers: dict[str, str | None]) -> dict:
    questions = []
    for question_id, text in answers.items():
        answer = {"answer": text, "citations": [], "answerable": True} if text is not None else None
        questions.append({"question_id": question_id, "answer": answer})
    return {"layers": asdict(layers), "questions": questions}


def record_evaluation(dataset: dict | None = None, code: str = "6173bc2") -> dict:
    other_context = replace(BASELINE_LAYERS, context="top10-plus-named-cards")
    return {"dataset": dataset or {"version": "v2", "split": "dev"}, "code": code,
            "runs": [record_run(other_context, {"card/tide.brinesong/cost": "It costs 3 Shards."}),
                     record_run(BASELINE_LAYERS, {"card/tide.brinesong/cost": "Brinesong costs 2 Shards.",
                                                  "unanswerable/keyword/rampage/1": "No such keyword.",
                                                  "rule/2.2": None})]}


def build_answer_repository(newest: dict | None = None) -> AnswerEvaluationRepositoryInMemory:
    return AnswerEvaluationRepositoryInMemory({"v2/dev/2026-11-07T23-26-05Z.json": {"runs": []},
                                               NEWEST: newest or record_evaluation()})


@pytest.fixture
def root(tmp_path):
    jsonl.write(tmp_path / "evals" / "datasets" / "v2" / "dataset-dev.jsonl", ROWS)
    return tmp_path


def test_lists_the_key_facts_of_each_answer_of_the_baseline_s_run_in_the_newest_evaluation_with_no_verdict(root):
    label_repository = KeyFactLabelRepositoryInMemory()

    labels = write_labels_to_fill(root, "v2", "dev", None, build_answer_repository(), label_repository)

    assert labels.answers_evaluation == NEWEST
    assert labels.layers == BASELINE_LAYERS
    assert labels.verdict_meanings == VERDICT_MEANINGS
    assert labels.answers == [LabeledAnswer("card/tide.brinesong/cost", "factual", "How much does Brinesong cost?",
                                            "Brinesong costs 2 Shards.",
                                            [FactLabel("Brinesong costs 2 Shards.", None)])], \
        "a question with no key fact, or no answer, has nothing to label"
    assert label_repository.labels == labels


def test_refuses_to_write_over_labels_that_exist(root):
    label_repository = KeyFactLabelRepositoryInMemory(build_labels(Verdict.STATES))

    with pytest.raises(FileExistsError):
        write_labels_to_fill(root, "v2", "dev", None, build_answer_repository(), label_repository)
    assert label_repository.labels == build_labels(Verdict.STATES)


def test_refuses_answers_of_another_split_or_recorded_with_uncommitted_changes(root):
    other_split = build_answer_repository(record_evaluation(dataset={"version": "v1", "split": "dev"}))
    dirty = build_answer_repository(record_evaluation(code="6173bc2-dirty"))

    with pytest.raises(ValueError, match="not v2 dev"):
        write_labels_to_fill(root, "v2", "dev", NEWEST, other_split, KeyFactLabelRepositoryInMemory())
    with pytest.raises(ValueError, match="uncommitted"):
        write_labels_to_fill(root, "v2", "dev", None, dirty, KeyFactLabelRepositoryInMemory())


def test_says_when_the_split_has_no_answers_evaluation(root):
    with pytest.raises(LookupError, match="No answers' evaluation"):
        write_labels_to_fill(root, "v2", "dev", None, AnswerEvaluationRepositoryInMemory({}),
                             KeyFactLabelRepositoryInMemory())
