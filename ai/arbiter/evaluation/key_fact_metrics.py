"""
The key-fact metrics of one question: how much of the outcome an answer gives, from the extractor's verdict on each
key fact the engine wrote for its question (design doc §6.3). Like the answer metrics, each scores one answer from 0 to
1, or gives None for a question with no key fact, and describes itself. `KEY_FACT_METRICS` lists them.
"""

from abc import ABC, abstractmethod

from arbiter.evaluation.answer_keys import AnswerKey
from arbiter.evaluation.answer_metrics import QuestionMetric
from arbiter.evaluation.key_facts.fact_reading import Verdict


class KeyFactMetric(QuestionMetric, ABC):
    """A metric computed from the verdicts a key-fact extractor gave on the answer."""

    @abstractmethod
    def score(self, answer_key: AnswerKey, verdicts: list[Verdict] | None) -> float | None:
        """Its value for one question, None when the question has no key fact. `verdicts` holds the verdict on each key
        fact, in the engine's order; it is None when no attempt gave a valid answer, so no fact was read."""


class KeyFactsStated(KeyFactMetric):
    def __init__(self) -> None:
        super().__init__(
            key="key_facts_stated", name="Key facts stated",
            what="Out of the key facts of a question, the share its answer states.",
            how="The engine writes the key facts of each question: \"Ash Warden is destroyed.\" The extractor reads "
                "each one in the answer and says whether the answer states it, contradicts it or does not mention "
                "it. Divide the facts it states by the facts there are: 6 out of 7 gives 86%. A question with no "
                "answer gets 0. Questions that have no answer to give are left out. Then take the average over the "
                "questions, each weighing the same whatever its number of facts.",
            represents="How much of the outcome the player gets. A missing or contradicted fact costs one fact out of "
                       "the question's facts. What the answer adds is not counted, unless it contradicts a key fact. "
                       "The extractor errs too: read its error rate against the labels.")

    def score(self, answer_key: AnswerKey, verdicts: list[Verdict] | None) -> float | None:
        if not answer_key.key_facts:
            return None
        if verdicts is None:
            return 0.0
        stated = 0
        for verdict in verdicts:
            if verdict == Verdict.STATES:
                stated += 1
        return stated / len(verdicts)


class CorrectAnswer(KeyFactMetric):
    def __init__(self) -> None:
        super().__init__(
            key="correct_answer", name="Correct answers",
            what="Out of the questions that have an answer, the share whose answer states every key fact.",
            how="Count 1 for an answer that states every key fact of its question, which leaves none contradicted, "
                "and 0 for one that misses or contradicts one, or for no answer. Questions that have no answer to give "
                "are left out. Then take the average over the questions.",
            represents="Whether the player gets the whole outcome. One fact missing makes the answer wrong, even a "
                       "minor one such as a spell going to the graveyard: read it with key facts stated.")

    def score(self, answer_key: AnswerKey, verdicts: list[Verdict] | None) -> float | None:
        if not answer_key.key_facts:
            return None
        if verdicts is None:
            return 0.0
        for verdict in verdicts:
            if verdict != Verdict.STATES:
                return 0.0
        return 1.0


class NoContradiction(KeyFactMetric):
    def __init__(self) -> None:
        super().__init__(
            key="no_contradiction", name="No contradiction",
            what="Out of the questions that have an answer, the share whose answer contradicts no key fact.",
            how="Count 0 for an answer that contradicts at least one key fact of its question: another number, "
                "another card or another outcome. Count 1 for the others, and 0 for no answer. Questions that have no "
                "answer to give are left out. Then take the average over the questions.",
            represents="How rarely the Arbiter tells the player a wrong outcome, the worst error for a referee: 100% "
                       "means it never does. An answer that leaves facts out, or refuses, contradicts none: read it "
                       "with key facts stated.")

    def score(self, answer_key: AnswerKey, verdicts: list[Verdict] | None) -> float | None:
        if not answer_key.key_facts:
            return None
        if verdicts is None:
            return 0.0
        for verdict in verdicts:
            if verdict == Verdict.CONTRADICTS:
                return 0.0
        return 1.0


KEY_FACT_METRICS: list[KeyFactMetric] = [KeyFactsStated(), CorrectAnswer(), NoContradiction()]
"""Every key-fact metric the evaluation scores, in the order a report shows them."""
