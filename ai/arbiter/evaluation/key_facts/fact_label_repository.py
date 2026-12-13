"""
Where the labels are kept: one file per dataset split, `evals/labels/<version>/<split>/key-facts.json`, committed
with the code, whose verdicts are filled in once it is written.
"""

from abc import ABC, abstractmethod
from pathlib import Path

from arbiter.evaluation.key_facts.fact_labels import KeyFactLabels
from arbiter.evaluation.key_facts.fact_labels_json import convert_json_to_labels, convert_labels_to_json
from rag.evaluation.code_commit import run_git

LABELS_DIR = Path("evals") / "labels"


class KeyFactLabelRepository(ABC):

    @abstractmethod
    def find_labels(self, version: str, split: str) -> KeyFactLabels | None:
        """The split's labels, None when none were written."""

    @abstractmethod
    def save_labels(self, labels: KeyFactLabels) -> str:
        """Saves the labels of their split. Returns where they are."""

    @abstractmethod
    def are_committed(self, version: str, split: str) -> bool:
        """Whether the split's labels are kept as they are: an evaluation can then say which labels it scored by its
        commit alone."""


class KeyFactLabelRepositoryFile(KeyFactLabelRepository):

    def __init__(self, root: Path) -> None:
        self._root = root

    def find_labels(self, version: str, split: str) -> KeyFactLabels | None:
        file = self._locate(version, split)
        if not file.exists():
            return None
        return convert_json_to_labels(file.read_text(encoding="utf-8"))

    def save_labels(self, labels: KeyFactLabels) -> str:
        file = self._locate(labels.version, labels.split)
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(convert_labels_to_json(labels), encoding="utf-8", newline="\n")
        return str(file)

    def are_committed(self, version: str, split: str) -> bool:
        """Git shows no change of the file: neither new nor edited since its last commit."""
        path = self._locate(version, split).relative_to(self._root).as_posix()
        return run_git(self._root, "status", "--porcelain", "--", path) == ""

    def _locate(self, version: str, split: str) -> Path:
        return self._root / LABELS_DIR / version / split / "key-facts.json"
