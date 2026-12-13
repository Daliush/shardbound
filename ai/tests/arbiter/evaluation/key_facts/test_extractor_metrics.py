import pytest

from arbiter.evaluation.key_facts.extractor_metrics import EXTRACTOR_METRICS, Agreement, StatesPrecision, StatesRecall
from arbiter.evaluation.key_facts.fact_reading import Verdict

STATES = Verdict.STATES
CONTRADICTS = Verdict.CONTRADICTS
NOT_MENTIONED = Verdict.NOT_MENTIONED


@pytest.mark.parametrize("label, verdict, agreement, precision, recall", [
    (STATES, STATES, 1.0, 1.0, 1.0),
    (STATES, NOT_MENTIONED, 0.0, None, 0.0),
    (NOT_MENTIONED, STATES, 0.0, 0.0, None),
    (CONTRADICTS, STATES, 0.0, 0.0, None),
    (CONTRADICTS, CONTRADICTS, 1.0, None, None),
    (NOT_MENTIONED, CONTRADICTS, 0.0, None, None),
])
def test_scores_a_verdict_against_the_label(label, verdict, agreement, precision, recall):
    assert Agreement().score(label, verdict) == agreement
    assert StatesPrecision().score(label, verdict) == precision
    assert StatesRecall().score(label, verdict) == recall


def test_each_metric_describes_itself_as_a_share():
    keys = []
    for metric in EXTRACTOR_METRICS:
        keys.append(metric.key)
        assert metric.description.path == f"mean_{metric.key}"
        assert metric.description.display.value == "share"
        assert metric.description.what and metric.description.how and metric.description.represents

    assert keys == ["agreement", "states_precision", "states_recall"]
