"""
The extractor metrics: how an extractor's verdict on a key fact compares with the label's (design doc
§6.3). Each scores one fact from 0 to 1, or gives None for a fact it does not apply to, which the mean of a group leaves
out; each says what it does, how and what it represents, like the answer metrics. `EXTRACTOR_METRICS` lists every
metric the evaluation scores.
"""

from abc import ABC, abstractmethod

from arbiter.evaluation.key_facts.fact_reading import Verdict
from rag.evaluation.metric_description import Display, MetricDescription


class ExtractorMetric(ABC):

    def __init__(self, key: str, name: str, what: str, how: str, represents: str) -> None:
        self.key = key
        """Where its value is in a fact's result: `agreement`. A group's scores hold its mean at `mean_` and the key."""
        self.description = MetricDescription(path=f"mean_{key}", name=name, display=Display.SHARE, what=what, how=how,
                                             represents=represents)

    @abstractmethod
    def score(self, label: Verdict, verdict: Verdict) -> float | None:
        """Its value for one fact, the label's verdict against the extractor's; None when it does not apply."""


class Agreement(ExtractorMetric):
    def __init__(self) -> None:
        super().__init__(
            key="agreement", name="Agreement",
            what="Out of the labeled facts, the share the extractor gives the label's verdict.",
            how="For each fact, the extractor says whether the answer states it, contradicts it or does not mention "
                "it, and so does the label, the reference. Count 1 when both say the same, 0 otherwise. Then take the "
                "average over the facts.",
            represents="How often the extractor reads an answer as the label does. Every error weighs the same: read "
                       "the precision and the recall of \"states\" for the errors that move a score.")

    def score(self, label: Verdict, verdict: Verdict) -> float | None:
        return 1.0 if verdict == label else 0.0


class StatesPrecision(ExtractorMetric):
    def __init__(self) -> None:
        super().__init__(
            key="states_precision", name="Precision of \"states\"",
            what="Out of the facts the extractor reads as stated, the share the label reads as stated too.",
            how="Only the facts the extractor reads as stated count. Count 1 when the label says stated, 0 "
                "when it says contradicted or not mentioned. Then take the average over these facts.",
            represents="How far to trust the extractor when it says an answer states a fact. A fact read as stated "
                       "by mistake makes a wrong answer look right, and raises the share of correct answers.")

    def score(self, label: Verdict, verdict: Verdict) -> float | None:
        if verdict != Verdict.STATES:
            return None
        return 1.0 if label == Verdict.STATES else 0.0


class StatesRecall(ExtractorMetric):
    def __init__(self) -> None:
        super().__init__(
            key="states_recall", name="Recall of \"states\"",
            what="Out of the facts the label reads as stated, the share the extractor reads as stated too.",
            how="Only the facts labeled stated count. Count 1 when the extractor reads them as stated too, 0 "
                "otherwise. Then take the average over these facts.",
            represents="How rarely the extractor misses a fact an answer states. A missed fact makes a right answer "
                       "look wrong, and lowers the share of correct answers.")

    def score(self, label: Verdict, verdict: Verdict) -> float | None:
        if label != Verdict.STATES:
            return None
        return 1.0 if verdict == Verdict.STATES else 0.0


EXTRACTOR_METRICS: list[ExtractorMetric] = [Agreement(), StatesPrecision(), StatesRecall()]
"""Every extractor metric the evaluation scores, in the order a report shows them."""
