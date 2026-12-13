from arbiter.evaluation.key_facts.extractors.jev.jev_extractor import JevExtractor
from arbiter.evaluation.key_facts.extractors.luna.luna_extractor import LunaExtractor
from arbiter.evaluation.key_facts.extractors.registry import (BASELINE_EXTRACTOR, JEV_PRICE, LUNA_6_PRICE,
                                                              build_extractor, list_extractor_names)


def test_names_luna_6_the_baseline_and_jev_its_variant():
    assert list_extractor_names() == ["luna-6", "jev"]
    assert BASELINE_EXTRACTOR == "luna-6"


def test_builds_each_extractor_under_its_name_without_a_key():
    luna = build_extractor("luna-6")
    jev = build_extractor("jev")

    assert isinstance(luna, LunaExtractor) and luna.name == "luna-6"
    assert luna.settings["model"] == "gpt-6-luna"
    assert luna.price == LUNA_6_PRICE
    assert isinstance(jev, JevExtractor) and jev.name == "jev"
    assert jev.settings["model"] == "jev-latest"
    assert jev.price == JEV_PRICE
