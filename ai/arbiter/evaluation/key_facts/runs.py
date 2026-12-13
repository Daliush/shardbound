"""An evaluation of the key-fact extractors and its runs: which extractor read the labeled facts, and its report."""

from dataclasses import dataclass
from datetime import datetime

from arbiter.evaluation.key_facts.extractor_scores import ExtractorReport
from arbiter.generation.completion import Price
from rag.evaluation.metric_description import MetricDescription
from rag.evaluation.runs import Layers


@dataclass(frozen=True)
class ExtractorRun:
    extractor: str
    """The extractor's name in its registry: `luna-6`."""
    description: str
    """What the extractor is, as it describes itself."""
    settings: dict[str, str | int]
    """Everything that changes what its model returns, as the cache keys a reading by it."""
    price: Price
    """The price the costs were computed at."""
    report: ExtractorReport


@dataclass(frozen=True)
class ExtractorEvaluation:
    """One `evaluate` command: when, on which code and labels, why, and the runs it scored."""

    version: str
    split: str
    evaluated_at: datetime
    code_commit: str
    description: str
    """Why it was run, as whoever ran it wrote it: "Step 10: Luna 6 and Jev against the labels"."""
    answers_evaluation: str
    """The answers' evaluation whose answers were labeled: "v2/dev/2026-11-13T14-09-51Z.json"."""
    answers_layers: Layers
    """The run of that evaluation whose answers were labeled."""
    metrics: list[MetricDescription]
    """Every value of the runs' scores, as the code that computes it describes it."""
    runs: list[ExtractorRun]
