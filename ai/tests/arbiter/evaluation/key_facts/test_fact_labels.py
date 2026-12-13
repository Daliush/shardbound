import json
import subprocess

import pytest

from arbiter.evaluation.key_facts.fact_label_repository import KeyFactLabelRepositoryFile
from arbiter.evaluation.key_facts.fact_labels import LabeledFact
from arbiter.evaluation.key_facts.fact_labels_json import convert_json_to_labels, convert_labels_to_json
from arbiter.evaluation.key_facts.fact_reading import VERDICT_MEANINGS, FactInAnswer, Verdict
from tests.arbiter.evaluation.key_facts.fakes import ANSWER, QUESTION, build_labels


def test_lists_only_the_facts_that_have_a_verdict_each_in_its_answer():
    labels = build_labels(Verdict.STATES, None, Verdict.CONTRADICTS)

    assert labels.list_labeled_facts() == [
        LabeledFact("echo/ember.ash-warden/neutral.tempest", "interaction",
                    FactInAnswer(QUESTION, ANSWER, "Ash Warden is destroyed."), Verdict.STATES),
        LabeledFact("echo/ember.ash-warden/neutral.tempest", "interaction",
                    FactInAnswer(QUESTION, ANSWER, "Your opponent takes 2 damage."), Verdict.CONTRADICTS),
    ]
    assert labels.count_facts() == 3


def test_writes_each_fact_with_a_null_verdict_to_fill_in_and_what_each_verdict_means():
    document = json.loads(convert_labels_to_json(build_labels(None, Verdict.NOT_MENTIONED)))

    assert list(document) == ["dataset", "answers_evaluation", "layers", "verdicts", "answers"]
    assert document["verdicts"]["states"] == VERDICT_MEANINGS[Verdict.STATES]
    assert document["answers"][0]["facts"] == [{"fact": "Ash Warden is destroyed.", "verdict": None},
                                               {"fact": "Cinder Bite echoes at 50%.", "verdict": "not_mentioned"}]


def test_reads_back_the_labels_it_wrote():
    labels = build_labels(Verdict.STATES, None, Verdict.CONTRADICTS, Verdict.NOT_MENTIONED)

    assert convert_json_to_labels(convert_labels_to_json(labels)) == labels


def test_names_the_fact_whose_verdict_is_none_of_the_three():
    text = convert_labels_to_json(build_labels(Verdict.STATES)).replace('"verdict": "states"', '"verdict": "stated"')

    with pytest.raises(ValueError, match="Ash Warden is destroyed.*\"stated\" is none of states, contradicts"):
        convert_json_to_labels(text)


def test_keeps_the_labels_of_a_split_in_one_file_and_finds_none_before_it_is_written(tmp_path):
    repository = KeyFactLabelRepositoryFile(tmp_path)
    assert repository.find_labels("v2", "dev") is None

    saved = repository.save_labels(build_labels(Verdict.STATES))

    assert saved == str(tmp_path / "evals" / "labels" / "v2" / "dev" / "key-facts.json")
    assert repository.find_labels("v2", "dev") == build_labels(Verdict.STATES)


def test_says_the_labels_are_committed_only_while_git_shows_no_change_of_their_file(tmp_path):
    def git(*arguments: str) -> None:
        subprocess.run(["git", "-c", "user.name=test", "-c", "user.email=test@example.com", *arguments], cwd=tmp_path,
                       check=True, capture_output=True)

    git("init")
    repository = KeyFactLabelRepositoryFile(tmp_path)
    repository.save_labels(build_labels(None))
    assert not repository.are_committed("v2", "dev"), "a new file"

    git("add", ".")
    git("commit", "-m", "labels")
    assert repository.are_committed("v2", "dev")

    repository.save_labels(build_labels(Verdict.STATES))
    assert not repository.are_committed("v2", "dev"), "a verdict given since"
