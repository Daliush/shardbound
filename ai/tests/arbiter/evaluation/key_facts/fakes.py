from arbiter.evaluation.answer_evaluation_repository import AnswerEvaluationRepository
from arbiter.evaluation.key_facts.extractors import KeyFactExtractor
from arbiter.evaluation.key_facts.extractors.reading_cache import ReadingCache
from arbiter.evaluation.key_facts.fact_label_repository import KeyFactLabelRepository
from arbiter.evaluation.key_facts.fact_labels import FactLabel, KeyFactLabels, LabeledAnswer
from arbiter.evaluation.key_facts.fact_reading import VERDICT_MEANINGS, FactInAnswer, FactReading, Verdict
from arbiter.evaluation.runs import AnswerEvaluation
from arbiter.generation.completion import Price, Usage
from rag.evaluation.runs import Layers

SCRIPTED_PRICE = Price(input_per_million=1.0, output_per_million=5.0)
SECONDS_PER_CALL = 0.5
LAYERS = Layers(retriever="rrf-bm25-dense", expand="refs", rerank="minilm-l6", context="top10-plus-named-cards-refs",
                answer="claude-haiku-5.5")
QUESTION = "I have Ash Warden on my board, and my opponent has no unit. What happens if I cast Tempest?"
ANSWER = "Tempest destroys Ash Warden. Its Cinder Bite echoes at 50% and deals 2 damage to your opponent."


class ScriptedExtractor(KeyFactExtractor):
    """Gives the verdicts it is given, one per call, each 300 tokens in and 10 out in 0.5 s, and keeps the facts it
    read: the model, in tests."""

    def __init__(self, verdicts: list[Verdict], cache: ReadingCache | None = None, name: str = "scripted") -> None:
        super().__init__(name, cache)
        self._verdicts = list(verdicts)
        self.facts: list[FactInAnswer] = []

    @property
    def description(self) -> str:
        return "scripted verdicts"

    @property
    def settings(self) -> dict[str, str | int]:
        return {"model": "scripted"}

    @property
    def price(self) -> Price:
        return SCRIPTED_PRICE

    def ask_model(self, fact: FactInAnswer) -> FactReading:
        self.facts.append(fact)
        return FactReading(self._verdicts.pop(0), 0.9, "scripted-1", Usage(300, 10), SECONDS_PER_CALL)


class KeyFactLabelRepositoryInMemory(KeyFactLabelRepository):

    def __init__(self, labels: KeyFactLabels | None = None, committed: bool = True) -> None:
        self.labels = labels
        self.committed = committed

    def find_labels(self, version: str, split: str) -> KeyFactLabels | None:
        return self.labels

    def save_labels(self, labels: KeyFactLabels) -> str:
        self.labels = labels
        return "in memory"

    def are_committed(self, version: str, split: str) -> bool:
        return self.committed


class AnswerEvaluationRepositoryInMemory(AnswerEvaluationRepository):
    """Holds documents already written, by name."""

    def __init__(self, documents: dict[str, dict]) -> None:
        self._documents = documents

    def save_evaluation(self, evaluation: AnswerEvaluation) -> str:
        raise NotImplementedError

    def find_newest_evaluation_name(self, version: str, split: str) -> str | None:
        names = sorted(self._documents)
        return names[-1] if names else None

    def read_evaluation(self, name: str) -> dict:
        return self._documents[name]


def build_labels(*verdicts: Verdict | None) -> KeyFactLabels:
    """One answer about Ash Warden and Tempest, with a fact per verdict given, in this order: "Ash Warden is
    destroyed.", "Cinder Bite echoes at 50%.", "Your opponent takes 2 damage.", then "You draw a card."."""
    facts = ["Ash Warden is destroyed.", "Cinder Bite echoes at 50%.", "Your opponent takes 2 damage.",
             "You draw a card."]
    labels = []
    for index, verdict in enumerate(verdicts):
        labels.append(FactLabel(facts[index], verdict))
    answer = LabeledAnswer("echo/ember.ash-warden/neutral.tempest", "interaction", QUESTION, ANSWER, labels)
    return KeyFactLabels("v2", "dev", "v2/dev/2026-11-13T14-09-51Z.json", LAYERS, dict(VERDICT_MEANINGS), [answer])
