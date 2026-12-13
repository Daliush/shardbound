"""The key-fact extractors: each reads one key fact in one answer with one model, and says whether the answer states
it, contradicts it or does not mention it (design doc §6.3)."""

from abc import ABC, abstractmethod

from arbiter.evaluation.key_facts.extractors.reading_cache import ReadingCache
from arbiter.evaluation.key_facts.fact_reading import FactInAnswer, FactReading
from arbiter.generation.completion import Price


class KeyFactExtractor(ABC):
    """One way of reading a key fact in an answer, under the name its registry gives it."""

    def __init__(self, name: str, cache: ReadingCache | None = None) -> None:
        self.name = name
        self._cache = cache

    @property
    @abstractmethod
    def description(self) -> str:
        """What it is, written from its settings for whoever reads an evaluation."""

    @property
    @abstractmethod
    def settings(self) -> dict[str, str | int]:
        """Everything that changes what the model returns, its model first: a reading is cached by them."""

    @property
    @abstractmethod
    def price(self) -> Price:
        """What its model's tokens cost, for the cost of each reading."""

    @abstractmethod
    def ask_model(self, fact: FactInAnswer) -> FactReading:
        """The model's verdict on `fact`, from one call."""

    def read_fact(self, fact: FactInAnswer) -> FactReading:
        """The kept reading of `fact` when there is one; else the model's, kept."""
        if self._cache is None:
            return self.ask_model(fact)
        reading = self._cache.find_reading(self.settings, fact)
        if reading is None:
            reading = self.ask_model(fact)
            self._cache.save_reading(self.settings, fact, reading)
        return reading
