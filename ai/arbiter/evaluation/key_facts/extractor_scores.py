"""The result of each fact an extractor read, and the scores of a group of facts: the extractor metrics, the tokens,
the cost and the time."""

from dataclasses import dataclass

from arbiter.evaluation.key_facts.extractor_metrics import EXTRACTOR_METRICS
from arbiter.evaluation.key_facts.fact_labels import LabeledFact
from arbiter.evaluation.key_facts.fact_reading import FactReading, Verdict
from arbiter.generation.completion import Price
from rag.evaluation.metric_description import Display, MetricDescription
from rag.evaluation.scores import find_percentile

LATENCY_MEANING = "How long the extractor takes to read a fact, as its API took when it first read it. Lower is better."

GROUP_VALUE_DESCRIPTIONS = [
    MetricDescription(
        path="fact_count", name="Facts", display=Display.COUNT,
        what="How many facts the extractor read.",
        how="Every labeled fact, of the split or of one category of questions.",
        represents="How much to trust a score. The fewer the facts, the more a single fact moves it."),
    MetricDescription(
        path="mean_input_tokens", name="Input tokens", display=Display.COUNT,
        what="How many tokens the model reads for a fact, on average.",
        how="The input tokens of each fact's call, averaged over the facts.",
        represents="Most of it is the answer, read again for each of its facts."),
    MetricDescription(
        path="mean_output_tokens", name="Output tokens", display=Display.COUNT,
        what="How many tokens the model writes for a fact, on average, its thinking included.",
        how="The output tokens of each fact's call, averaged over the facts.",
        represents="How much the model writes and thinks, which the latency and the cost follow."),
    MetricDescription(
        path="mean_cost_dollars", name="Cost", display=Display.DOLLARS,
        what="What reading a fact costs, on average, in US dollars.",
        how="For each fact, the tokens of its call at the model's list price per million tokens, input and output "
            "apart. Then take the average over the facts.",
        represents="What grading the answers costs: an answer has one to eight facts. Lower is better."),
    MetricDescription(
        path="latency_p50_seconds", name="Latency p50", display=Display.SECONDS,
        what="How long a typical fact takes to read.",
        how="The p50 is the time that half of the facts don't go over.",
        represents=LATENCY_MEANING),
    MetricDescription(
        path="latency_p95_seconds", name="Latency p95", display=Display.SECONDS,
        what="How long the slowest facts take to read.",
        how="The p95 is the time that 95% of the facts don't go over.",
        represents=LATENCY_MEANING),
]
"""The values of a group that are not the mean of a metric, which `score_group` computes itself."""


@dataclass(frozen=True)
class FactResult:
    """One fact's result: the label's verdict, the extractor's reading, each metric's value and what the
    reading cost."""

    question_id: str
    category: str
    fact: str
    label: Verdict
    reading: FactReading
    metric_values: dict[str, float | None]
    """Each extractor metric's value for this fact, by the metric's key, None when it does not apply."""
    cost_dollars: float


@dataclass(frozen=True)
class ExtractorScores:
    """The scores of a group of facts: all the facts of a run, or those of one category of questions."""

    fact_count: int
    metric_means: dict[str, float | None]
    """Each extractor metric averaged over the facts it applies to, by the metric's key; None when it applies to none
    of them."""
    metric_counts: dict[str, int]
    """How many facts each extractor metric scored, by the metric's key."""
    mean_input_tokens: float
    mean_output_tokens: float
    mean_cost_dollars: float
    latency_p50_seconds: float
    latency_p95_seconds: float


@dataclass(frozen=True)
class ExtractorReport:
    overall: ExtractorScores
    by_category: dict[str, ExtractorScores]
    facts: list[FactResult]


def list_metric_descriptions() -> list[MetricDescription]:
    """Every value the scores of a group hold, described: each extractor metric, how many facts it scored, then the
    values only a group has."""
    descriptions = []
    for metric in EXTRACTOR_METRICS:
        descriptions.append(metric.description)
    for metric in EXTRACTOR_METRICS:
        descriptions.append(describe_metric_count(metric.description))
    descriptions.extend(GROUP_VALUE_DESCRIPTIONS)
    return descriptions


def describe_metric_count(description: MetricDescription) -> MetricDescription:
    """What the number of facts a metric scored says, a value of every group."""
    return MetricDescription(
        path=f"scored_{description.path.removeprefix('mean_')}", name=f"{description.name}: facts",
        display=Display.COUNT,
        what=f"How many facts {description.name} scored.",
        how=f"The facts {description.name} applies to, as its own description says.",
        represents=f"How much to trust {description.name}. The fewer the facts, the more a single fact moves it.")


def score_reading(labeled_fact: LabeledFact, reading: FactReading, price: Price) -> FactResult:
    """One fact's result: each extractor metric's value for the reading, and what the reading cost."""
    metric_values = {}
    for metric in EXTRACTOR_METRICS:
        metric_values[metric.key] = metric.score(labeled_fact.verdict, reading.verdict)
    return FactResult(question_id=labeled_fact.question_id, category=labeled_fact.category,
                      fact=labeled_fact.fact_in_answer.fact, label=labeled_fact.verdict, reading=reading,
                      metric_values=metric_values, cost_dollars=price.cost_of(reading.usage))


def report_readings(results: list[FactResult]) -> ExtractorReport:
    """The scores of all the facts and of each category of questions, and every fact's result."""
    results_by_category: dict[str, list[FactResult]] = {}
    for result in results:
        results_by_category.setdefault(result.category, []).append(result)
    by_category = {}
    for category in sorted(results_by_category):
        by_category[category] = score_group(results_by_category[category])
    return ExtractorReport(overall=score_group(results), by_category=by_category, facts=results)


def score_group(results: list[FactResult]) -> ExtractorScores:
    """
    The scores of a group of facts. Each extractor metric is averaged over the facts it applies to, every fact
    weighing the same. The tokens and the cost are averaged over every fact, and the latency p50 and p95 read from the
    time each fact took.
    """
    metric_means = {}
    metric_counts = {}
    for metric in EXTRACTOR_METRICS:
        values = list_metric_values(results, metric.key)
        metric_means[metric.key] = sum(values) / len(values) if values else None
        metric_counts[metric.key] = len(values)
    seconds = []
    input_tokens = 0
    output_tokens = 0
    cost_dollars = 0.0
    for result in results:
        seconds.append(result.reading.seconds)
        input_tokens += result.reading.usage.input_tokens
        output_tokens += result.reading.usage.output_tokens
        cost_dollars += result.cost_dollars
    return ExtractorScores(fact_count=len(results), metric_means=metric_means, metric_counts=metric_counts,
                           mean_input_tokens=input_tokens / len(results),
                           mean_output_tokens=output_tokens / len(results),
                           mean_cost_dollars=cost_dollars / len(results),
                           latency_p50_seconds=find_percentile(seconds, 50),
                           latency_p95_seconds=find_percentile(seconds, 95))


def count_answering_models(results: list[FactResult]) -> dict[str, int]:
    """How many facts each model read, by the name its API gave: a model that names no fixed version, such as
    `jev-latest`, may have answered as two versions."""
    counts: dict[str, int] = {}
    for result in results:
        counts[result.reading.model] = counts.get(result.reading.model, 0) + 1
    return counts


def list_metric_values(results: list[FactResult], key: str) -> list[float]:
    """The metric's value for each fact it applies to."""
    values = []
    for result in results:
        value = result.metric_values[key]
        if value is not None:
            values.append(value)
    return values
