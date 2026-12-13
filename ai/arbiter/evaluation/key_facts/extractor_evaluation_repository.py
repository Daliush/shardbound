"""
Where the extractors' evaluations are kept: `evals/extractors/`, beside the answers' `evals/answers/`. A storage only
writes the document `extractor_evaluation_json.py` gives it, under the name it gives.
"""

from abc import ABC, abstractmethod
from pathlib import Path

from arbiter.evaluation.key_facts.extractor_evaluation_json import convert_evaluation_to_json, name_evaluation
from arbiter.evaluation.key_facts.runs import ExtractorEvaluation

EXTRACTORS_DIR = Path("evals") / "extractors"


class ExtractorEvaluationRepository(ABC):

    @abstractmethod
    def save_evaluation(self, evaluation: ExtractorEvaluation) -> str:
        """Saves the evaluation as a new document. Returns where it is."""


class ExtractorEvaluationRepositoryFile(ExtractorEvaluationRepository):
    """`evals/extractors/<version>/<split>/<timestamp>.json` in the repository, committed with the code."""

    def __init__(self, root: Path) -> None:
        self._folder = root / EXTRACTORS_DIR

    def save_evaluation(self, evaluation: ExtractorEvaluation) -> str:
        file = self._folder / name_evaluation(evaluation)
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(convert_evaluation_to_json(evaluation), encoding="utf-8", newline="\n")
        return str(file)
