"""
What a key-fact extractor works on: one key fact to look for in one answer, and the verdict it gives (design doc
§6.3). The verdicts mean the same for every extractor, in the same words, so that they are compared on one task.
"""

from dataclasses import dataclass
from enum import Enum

from arbiter.generation.completion import Usage


class Verdict(Enum):
    STATES = "states"
    CONTRADICTS = "contradicts"
    NOT_MENTIONED = "not_mentioned"


VERDICT_MEANINGS: dict[Verdict, str] = {
    Verdict.STATES: "The answer says the fact, in any words and with the same numbers. A fact with a condition counts "
                    "only if the answer states the condition too.",
    Verdict.CONTRADICTS: "The answer says something that makes the fact false: another number, another card or "
                         "another outcome.",
    Verdict.NOT_MENTIONED: "The answer neither states the fact nor contradicts it.",
}
"""What each verdict means, as every extractor is told and as the labels follow."""

READING_RULE = ("Judge only what the answer says. The question only tells who \"you\" is: a fact the question gives "
                "and the answer does not is not mentioned. Do not judge whether the fact or the answer is right.")
"""How to read an answer, as every extractor is told."""


@dataclass(frozen=True)
class FactInAnswer:
    """A key fact to look for in an answer, and the question the answer replies to."""

    question: str
    answer: str
    fact: str


@dataclass(frozen=True)
class FactReading:
    """What an extractor says of a fact in an answer, and what reading it cost."""

    verdict: Verdict
    confidence: float | None
    """How sure the model is, from 0 to 1, when it says: Jev does, Luna does not."""
    model: str
    """The model that read it, as its API names it: "jev-1.14.0" answers for "jev-latest"."""
    usage: Usage
    seconds: float
    """How long the call took. The cache keeps it, so a cached reading still says how long the model took."""
