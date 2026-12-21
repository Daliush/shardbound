"""The extractors' evaluation: each extractor reads every labeled key fact, then code compares its verdicts with
the labels."""

from datetime import datetime, timezone
from pathlib import Path

from arbiter.evaluation.key_facts.extractor_evaluation_repository import ExtractorEvaluationRepository
from arbiter.evaluation.key_facts.extractor_scores import list_metric_descriptions, report_readings, score_reading
from arbiter.evaluation.key_facts.extractors import KeyFactExtractor
from arbiter.evaluation.key_facts.extractors.reading_cache import CACHE_FOLDER, ReadingCache
from arbiter.evaluation.key_facts.extractors.registry import build_extractor
from arbiter.evaluation.key_facts.fact_label_repository import KeyFactLabelRepository
from arbiter.evaluation.key_facts.fact_labels import KeyFactLabels, LabeledFact
from arbiter.evaluation.key_facts.fact_reading import VERDICT_MEANINGS
from arbiter.evaluation.key_facts.runs import ExtractorEvaluation, ExtractorRun
from rag.evaluation.code_commit import read_code_commit


def evaluate_extractors(extractor_names: list[str], root: Path, version: str, split: str, description: str,
                        label_repository: KeyFactLabelRepository,
                        evaluation_repository: ExtractorEvaluationRepository) -> ExtractorEvaluation:
    """
    Each extractor, on every fact of the split's labels: one run per extractor, saved by `evaluation_repository` as a
    new document, with the `description` of why it was run.
    """
    labels = find_finished_labels(label_repository, version, split)
    evaluated_at = datetime.now(timezone.utc)
    code_commit = read_code_commit(root)
    labeled_facts = labels.list_labeled_facts()
    runs = []
    for extractor_name in extractor_names:
        extractor = build_extractor(extractor_name, ReadingCache(root / CACHE_FOLDER))
        runs.append(evaluate_run(extractor, labeled_facts))
    evaluation = ExtractorEvaluation(version=version, split=split, evaluated_at=evaluated_at, code_commit=code_commit,
                                     description=description, answers_evaluation=labels.answers_evaluation,
                                     answers_layers=labels.layers, metrics=list_metric_descriptions(), runs=runs)
    evaluation_repository.save_evaluation(evaluation)
    return evaluation


def find_finished_labels(label_repository: KeyFactLabelRepository, version: str, split: str) -> KeyFactLabels:
    """
    The split's labels, once every verdict is given and they are committed, under the meanings the
    extractors are told. A run on part of them would show the extractors' verdicts on facts still to label, and
    labels left uncommitted could change under a recorded evaluation.
    """
    labels = label_repository.find_labels(version, split)
    if labels is None:
        raise LookupError(f"No labels of {version} {split}: write them with `label`, then fill them in")
    missing = labels.count_facts() - len(labels.list_labeled_facts())
    if missing:
        raise LookupError(f"{missing} facts of {version} {split} have no verdict yet: give them all, then commit")
    if labels.verdict_meanings != VERDICT_MEANINGS:
        raise ValueError(f"The labels of {version} {split} were given under other meanings of the verdicts than the "
                         f"extractors are told")
    if not label_repository.are_committed(version, split):
        raise LookupError(f"Commit the labels of {version} {split} before evaluating: the evaluation names them by its "
                          f"commit")
    return labels


def evaluate_run(extractor: KeyFactExtractor, labeled_facts: list[LabeledFact]) -> ExtractorRun:
    """The extractor reads each fact, then its verdict is compared with the label."""
    results = []
    for labeled_fact in labeled_facts:
        reading = extractor.read_fact(labeled_fact.fact_in_answer)
        results.append(score_reading(labeled_fact, reading, extractor.price))
    return ExtractorRun(extractor.name, extractor.description, extractor.settings, extractor.price,
                        report_readings(results))
