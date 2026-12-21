"""Every key-fact extractor by name, as the command line knows them."""

from collections.abc import Callable

from arbiter.evaluation.key_facts.extractors import KeyFactExtractor
from arbiter.evaluation.key_facts.extractors.jev.jev_extractor import JevExtractor
from arbiter.evaluation.key_facts.extractors.luna.luna_extractor import LunaExtractor
from arbiter.evaluation.key_facts.extractors.reading_cache import ReadingCache
from arbiter.generation.completion import Price

LUNA_6_PRICE = Price(input_per_million=0.10, output_per_million=0.50)
"""gpt-6-luna's list price in December 2026, as price trackers give it."""

JEV_PRICE = Price(input_per_million=0.042, output_per_million=0.0)
"""Jev's list price in December 2026, as price trackers give it: its output tokens are free."""

EXTRACTOR_FACTORIES: dict[str, Callable[[str, ReadingCache | None], KeyFactExtractor]] = {
    "luna-6": lambda name, cache: LunaExtractor(name, "gpt-6-luna", "low", LUNA_6_PRICE, cache),
    "jev": lambda name, cache: JevExtractor(name, "jev-latest", JEV_PRICE, cache),
}
"""Name → how to build it from its name and the cache of its readings."""

BASELINE_EXTRACTOR = "luna-6"
"""The extractor every answer is graded with, chosen once against the v2 dev labels (design doc §6.3). It stays the
grader even if another later reads better: answers graded by two extractors could not be compared."""


def list_extractor_names() -> list[str]:
    return list(EXTRACTOR_FACTORIES)


def build_extractor(name: str, cache: ReadingCache | None = None) -> KeyFactExtractor:
    return EXTRACTOR_FACTORIES[name](name, cache)
