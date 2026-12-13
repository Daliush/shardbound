"""The labels files the repository holds still pair the engine's key facts with the answers they were written for: a
hand edit may change a verdict, never a fact, a question or an answer."""

from arbiter.evaluation.answer_evaluation_repository import AnswerEvaluationRepositoryFile
from arbiter.evaluation.evaluation_json import find_recorded_answers
from arbiter.evaluation.key_facts.fact_label_repository import LABELS_DIR
from arbiter.evaluation.key_facts.fact_labels import LabeledAnswer
from arbiter.evaluation.key_facts.fact_labels_json import convert_json_to_labels
from arbiter.evaluation.key_facts.fact_reading import VERDICT_MEANINGS
from arbiter.evaluation.key_facts.labeling_service import list_answers_to_label
from dataset import jsonl
from dataset.paths import dataset_dir, repo_root


def list_fact_texts(answers: list[LabeledAnswer]) -> list[tuple[str, str, str, str, list[str]]]:
    """Each answer as its question's id, category and text, the answer and its facts, its verdicts left out."""
    texts = []
    for answer in answers:
        facts = []
        for fact_label in answer.facts:
            facts.append(fact_label.fact)
        texts.append((answer.question_id, answer.category, answer.question, answer.answer, facts))
    return texts


def test_every_labels_file_holds_the_engine_s_key_facts_and_the_recorded_answers():
    root = repo_root()
    for file in sorted((root / LABELS_DIR).glob("*/*/key-facts.json")):
        labels = convert_json_to_labels(file.read_text(encoding="utf-8"))
        rows = jsonl.read(dataset_dir(root, labels.version) / f"dataset-{labels.split}.jsonl")
        document = AnswerEvaluationRepositoryFile(root).read_evaluation(labels.answers_evaluation)
        expected = list_answers_to_label(rows, find_recorded_answers(document, labels.layers))

        assert list_fact_texts(labels.answers) == list_fact_texts(expected), file.relative_to(root).as_posix()
        assert labels.verdict_meanings == VERDICT_MEANINGS, file.relative_to(root).as_posix()
