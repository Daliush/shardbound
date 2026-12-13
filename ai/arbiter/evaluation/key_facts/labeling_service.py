"""The file to label: every key fact of the answers one run recorded, with no verdict yet."""

from dataclasses import replace
from pathlib import Path

from arbiter.evaluation.answer_evaluation_repository import AnswerEvaluationRepository
from arbiter.evaluation.evaluation_json import find_recorded_answers
from arbiter.evaluation.key_facts.fact_label_repository import KeyFactLabelRepository
from arbiter.evaluation.key_facts.fact_labels import FactLabel, KeyFactLabels, LabeledAnswer
from arbiter.evaluation.key_facts.fact_reading import VERDICT_MEANINGS
from arbiter.generation.registry import BASELINE_GENERATOR
from dataset import jsonl
from dataset.paths import dataset_dir
from rag.baseline import BASELINE

BASELINE_LAYERS = replace(BASELINE, answer=BASELINE_GENERATOR)
"""The run whose answers are labeled: the baseline's pipeline and generator, what the Arbiter serves."""


def write_labels_to_fill(root: Path, version: str, split: str, answers_evaluation: str | None,
                         answer_repository: AnswerEvaluationRepository,
                         label_repository: KeyFactLabelRepository) -> KeyFactLabels:
    """
    The key facts of every answer the baseline's run recorded in `answers_evaluation`, the split's newest by default,
    each with no verdict, saved by `label_repository` to be filled in. Refuses when the split's labels exist, since
    they hold the verdicts given, and an answers' evaluation of another split or recorded with uncommitted changes.
    """
    if label_repository.find_labels(version, split) is not None:
        raise FileExistsError(f"The labels of {version} {split} exist: they hold the verdicts given")
    name = answers_evaluation or answer_repository.find_newest_evaluation_name(version, split)
    if name is None:
        raise LookupError(f"No answers' evaluation of {version} {split} to label")
    document = answer_repository.read_evaluation(name)
    check_answers_evaluation(document, name, version, split)
    rows = jsonl.read(dataset_dir(root, version) / f"dataset-{split}.jsonl")
    answers = list_answers_to_label(rows, find_recorded_answers(document, BASELINE_LAYERS))
    labels = KeyFactLabels(version, split, name, BASELINE_LAYERS, dict(VERDICT_MEANINGS), answers)
    label_repository.save_labels(labels)
    return labels


def check_answers_evaluation(document: dict, name: str, version: str, split: str) -> None:
    """Refuses an evaluation of another dataset split, whose answers would meet key facts written for other
    questions, and one recorded with uncommitted changes, whose answers no commit can give again."""
    if document["dataset"] != {"version": version, "split": split}:
        raise ValueError(f"answers/{name} answers {document['dataset']}, not {version} {split}")
    if document["code"].endswith("-dirty"):
        raise ValueError(f"answers/{name} was recorded with uncommitted changes")


def list_answers_to_label(rows: list[dict], recorded_answers: dict[str, str]) -> list[LabeledAnswer]:
    """Each dataset row that has key facts and a recorded answer, in the dataset's order, every fact with no verdict.
    A question with no answer to give has no key fact, and one the Arbiter gave no answer to has nothing to read."""
    answers = []
    for row in rows:
        answer = recorded_answers.get(row["id"])
        if row["key_facts"] and answer is not None:
            answers.append(LabeledAnswer(row["id"], row["category"], row["question"], answer,
                                         list_facts_to_label(row["key_facts"])))
    return answers


def list_facts_to_label(key_facts: list[str]) -> list[FactLabel]:
    facts = []
    for fact in key_facts:
        facts.append(FactLabel(fact, None))
    return facts
