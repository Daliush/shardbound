"""The answers' evaluation: the Arbiter answers every question of a split, the extractor reads each key fact in each
answer, then code scores each answer."""

from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

from arbiter.arbiter import Arbiter, read_indexed_chunks
from arbiter.evaluation.answer_evaluation_repository import AnswerEvaluationRepository
from arbiter.evaluation.answer_keys import AnswerKey, read_answer_keys
from arbiter.evaluation.answer_scores import KeyFactResult, list_metric_descriptions, report_answers, score_answer
from arbiter.evaluation.key_facts.extractors import KeyFactExtractor
from arbiter.evaluation.key_facts.extractors.reading_cache import CACHE_FOLDER as READING_CACHE_FOLDER
from arbiter.evaluation.key_facts.extractors.reading_cache import ReadingCache
from arbiter.evaluation.key_facts.extractors.registry import BASELINE_EXTRACTOR, build_extractor
from arbiter.evaluation.key_facts.fact_reading import FactInAnswer
from arbiter.evaluation.runs import AnswerEvaluation, AnswerRun, GradingExtractor
from arbiter.generation import Generator
from arbiter.generation.answer import Answer
from arbiter.generation.completion_cache import CACHE_FOLDER, CompletionCache
from arbiter.generation.registry import build_generator
from rag.baseline import BASELINE
from rag.contexts.registry import build_context
from rag.device import describe_device
from rag.evaluation.code_commit import read_code_commit
from rag.evaluation.runs import Layers
from rag.named_cards import NamedCardFinder
from rag.pipeline import Pipeline, build_ranking_techniques


def evaluate_answers(generator_names: list[str], context_names: list[str], root: Path, version: str, split: str,
                     description: str, repository: AnswerEvaluationRepository) -> AnswerEvaluation:
    """
    Each generator, answering from each context of the baseline's ranking, on every question of
    `dataset-<split>.jsonl`, unanswerable ones included: one run per context and generator, saved by `repository` as
    a new document, with the `description` of why it was run. The indexed chunks are read once, and the techniques
    that rank them are built once: every context cuts the same ranking, and the cards each question names are found
    in the same chunks. The baseline's extractor reads the key facts of every run, so that the runs are graded alike.
    """
    evaluated_at = datetime.now(timezone.utc)
    code_commit = read_code_commit(root)
    chunks = read_indexed_chunks()
    answer_keys = read_answer_keys(root, version, split, NamedCardFinder(chunks))
    ranking_techniques = build_ranking_techniques(BASELINE, chunks)
    extractor = build_extractor(BASELINE_EXTRACTOR, ReadingCache(root / READING_CACHE_FOLDER))
    runs = []
    for context_name in context_names:
        pipeline_layers = replace(BASELINE, context=context_name)
        pipeline = Pipeline(ranking_techniques, build_context(context_name, chunks), chunks)
        for generator_name in generator_names:
            generator = build_generator(generator_name, CompletionCache(root / CACHE_FOLDER))
            runs.append(evaluate_run(pipeline_layers, pipeline, generator, extractor, answer_keys))
    evaluation = AnswerEvaluation(version=version, split=split, evaluated_at=evaluated_at, code_commit=code_commit,
                                  device=describe_device(), description=description,
                                  metrics=list_metric_descriptions(), runs=runs)
    repository.save_evaluation(evaluation)
    return evaluation


def evaluate_run(pipeline_layers: Layers, pipeline: Pipeline, generator: Generator, extractor: KeyFactExtractor,
                 answer_keys: list[AnswerKey]) -> AnswerRun:
    """The Arbiter answers each question, the extractor reads each key fact in the answer, then the answer is scored
    against its key."""
    arbiter = Arbiter(pipeline, generator)
    results = []
    for answer_key in answer_keys:
        reply = arbiter.answer_question(answer_key.question)
        key_facts = read_key_facts(extractor, answer_key, reply.generation.answer)
        results.append(score_answer(answer_key, reply, generator.price, key_facts))
    layers = replace(pipeline_layers, answer=generator.name)
    grading_extractor = GradingExtractor(extractor.name, extractor.description, extractor.settings, extractor.price)
    return AnswerRun(layers, describe_run(pipeline_layers, generator), generator.settings, generator.price,
                     grading_extractor, report_answers(results))


def read_key_facts(extractor: KeyFactExtractor, answer_key: AnswerKey,
                   answer: Answer | None) -> list[KeyFactResult] | None:
    """
    The extractor's reading of each key fact of the question in the answer, in the engine's order; None when there is
    no answer to read. A refusal is read like any answer: its text is what the player gets.
    """
    if answer is None:
        return None
    key_facts = []
    for fact in answer_key.key_facts:
        reading = extractor.read_fact(FactInAnswer(answer_key.question, answer.answer, fact))
        key_facts.append(KeyFactResult(fact, reading, extractor.price.cost_of(reading.usage)))
    return key_facts


def describe_run(pipeline_layers: Layers, generator: Generator) -> str:
    """The pipeline by the names of its techniques, then the generator as it describes itself."""
    techniques = [pipeline_layers.retriever]
    for technique in (pipeline_layers.expand, pipeline_layers.rerank, pipeline_layers.context):
        if technique is not None:
            techniques.append(technique)
    return f"The context of {' + '.join(techniques)}; then {generator.description}"
