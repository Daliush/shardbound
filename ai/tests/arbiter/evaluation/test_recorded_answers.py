"""The answers' and the extractors' files the repository holds were recorded at a clean commit, like the reports the
RAG's gate checks."""

import json
import subprocess
from pathlib import Path

import pytest

from arbiter.evaluation.answer_evaluation_repository import ANSWERS_DIR
from arbiter.evaluation.key_facts.extractor_evaluation_repository import EXTRACTORS_DIR
from dataset.paths import repo_root


def list_tracked_evaluations(root: Path, folder: Path) -> list[Path]:
    """Every evaluation file of `folder` git tracks, a staged one included: an untracked file is still a draft."""
    listed = subprocess.run(["git", "ls-files", "--", folder.as_posix()], cwd=root, capture_output=True, text=True,
                            check=True).stdout
    files = []
    for line in listed.splitlines():
        if line.endswith(".json"):
            files.append(root / line)
    return files


@pytest.mark.parametrize("folder", [ANSWERS_DIR, EXTRACTORS_DIR])
def test_every_tracked_evaluation_file_was_recorded_at_a_clean_commit(folder):
    root = repo_root()
    dirty = []
    for file in list_tracked_evaluations(root, folder):
        if json.loads(file.read_text(encoding="utf-8"))["code"].endswith("-dirty"):
            dirty.append(file.relative_to(root).as_posix())

    assert dirty == [], "record it again at a clean commit: the cache makes it free"
