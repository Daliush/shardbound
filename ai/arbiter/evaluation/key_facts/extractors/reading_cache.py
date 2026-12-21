"""The readings kept on disk, in `ai/.cache/key-facts/`: a rerun costs nothing and reads the same verdicts."""

import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from arbiter.evaluation.key_facts.fact_reading import FactInAnswer, FactReading, Verdict
from arbiter.generation.completion import Usage

CACHE_FOLDER = Path("ai") / ".cache" / "key-facts"


class ReadingCache:
    """One file per reading, found by the extractor's settings and the fact in its answer."""

    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def find_reading(self, settings: dict[str, str | int], fact: FactInAnswer) -> FactReading | None:
        file = self._locate(settings, fact)
        if not file.exists():
            return None
        record = json.loads(file.read_text(encoding="utf-8"))
        return FactReading(Verdict(record["verdict"]), record["confidence"], record["model"], Usage(**record["usage"]),
                           record["seconds"])

    def save_reading(self, settings: dict[str, str | int], fact: FactInAnswer, reading: FactReading) -> None:
        file = self._locate(settings, fact)
        file.parent.mkdir(parents=True, exist_ok=True)
        record = {"settings": settings, "question": fact.question, "answer": fact.answer, "fact": fact.fact,
                  "verdict": reading.verdict.value, "confidence": reading.confidence, "model": reading.model,
                  "usage": asdict(reading.usage), "seconds": reading.seconds}
        file.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")

    def _locate(self, settings: dict[str, str | int], fact: FactInAnswer) -> Path:
        identity = [settings, fact.question, fact.answer, fact.fact]
        key = hashlib.sha256(json.dumps(identity, sort_keys=True).encode("utf-8")).hexdigest()
        return self._folder / key[:2] / f"{key}.json"
