"""
The reference verdicts on the key facts of recorded answers, the labels: what the extractors are measured against
(design doc §6.3). They never come from an extractor they measure.
"""

from dataclasses import dataclass

from arbiter.evaluation.key_facts.fact_reading import FactInAnswer, Verdict
from rag.evaluation.runs import Layers


@dataclass(frozen=True)
class FactLabel:
    fact: str
    verdict: Verdict | None
    """The label's verdict, None until it is given."""


@dataclass(frozen=True)
class LabeledAnswer:
    """One recorded answer, the question it replies to, and its key facts, each with its label."""

    question_id: str
    category: str
    question: str
    answer: str
    facts: list[FactLabel]


@dataclass(frozen=True)
class LabeledFact:
    """A key fact given a verdict, in the answer it is read in."""

    question_id: str
    category: str
    fact_in_answer: FactInAnswer
    verdict: Verdict


@dataclass(frozen=True)
class KeyFactLabels:
    """The labels of the key facts of every answer of one run of an answers' evaluation."""

    version: str
    split: str
    answers_evaluation: str
    """The answers' evaluation the answers come from: "v2/dev/2026-11-13T14-09-51Z.json"."""
    layers: Layers
    """The run of that evaluation whose answers are labeled."""
    verdict_meanings: dict[Verdict, str]
    """What each verdict meant when the file was written, as the labeling reads it."""
    answers: list[LabeledAnswer]

    def list_labeled_facts(self) -> list[LabeledFact]:
        """Every fact given a verdict, answer by answer: the others wait for theirs."""
        labeled_facts = []
        for answer in self.answers:
            for fact_label in answer.facts:
                if fact_label.verdict is not None:
                    labeled_facts.append(LabeledFact(answer.question_id, answer.category,
                                                     FactInAnswer(answer.question, answer.answer, fact_label.fact),
                                                     fact_label.verdict))
        return labeled_facts

    def count_facts(self) -> int:
        count = 0
        for answer in self.answers:
            count += len(answer.facts)
        return count
