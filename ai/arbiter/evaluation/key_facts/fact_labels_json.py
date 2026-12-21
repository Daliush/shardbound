"""
The labels as JSON, a file filled in once written: each fact's `verdict` is null until one of the three verdicts
is given, whose meanings the file holds, as the extractors are told them when the file is written.

{"dataset": {"version": "v2", "split": "dev"},
 "answers_evaluation": "v2/dev/2026-11-13T14-09-51Z.json",
 "layers": {"retriever": "rrf-bm25-dense", …, "answer": "claude-haiku-5.5"},
 "verdicts": {"states": "The answer says the fact, …", "contradicts": …, "not_mentioned": …},
 "answers": [{"question_id": …, "category": …, "question": …, "answer": …,
              "facts": [{"fact": "Ash Warden is destroyed.", "verdict": null}, …]}, …]}
"""

import json
from dataclasses import asdict

from arbiter.evaluation.key_facts.fact_labels import FactLabel, KeyFactLabels, LabeledAnswer
from arbiter.evaluation.key_facts.fact_reading import Verdict
from rag.evaluation.runs import Layers


def convert_labels_to_json(labels: KeyFactLabels) -> str:
    meanings = {}
    for verdict, meaning in labels.verdict_meanings.items():
        meanings[verdict.value] = meaning
    answers = []
    for answer in labels.answers:
        facts = []
        for fact_label in answer.facts:
            facts.append({"fact": fact_label.fact,
                          "verdict": fact_label.verdict.value if fact_label.verdict is not None else None})
        answers.append({"question_id": answer.question_id, "category": answer.category, "question": answer.question,
                        "answer": answer.answer, "facts": facts})
    document = {"dataset": {"version": labels.version, "split": labels.split},
                "answers_evaluation": labels.answers_evaluation,
                "layers": asdict(labels.layers),
                "verdicts": meanings,
                "answers": answers}
    return json.dumps(document, indent=1, ensure_ascii=False) + "\n"


def convert_json_to_labels(text: str) -> KeyFactLabels:
    """The labels a file holds. A verdict that is none of the three stops the reading, naming its fact."""
    document = json.loads(text)
    meanings = {}
    for value, meaning in document["verdicts"].items():
        meanings[Verdict(value)] = meaning
    answers = []
    for answer in document["answers"]:
        facts = []
        for fact in answer["facts"]:
            facts.append(FactLabel(fact["fact"],
                                   read_label_verdict(fact["verdict"], answer["question_id"], fact["fact"])))
        answers.append(LabeledAnswer(answer["question_id"], answer["category"], answer["question"], answer["answer"],
                                     facts))
    return KeyFactLabels(document["dataset"]["version"], document["dataset"]["split"], document["answers_evaluation"],
                         Layers(**document["layers"]), meanings, answers)


def read_label_verdict(value: str | None, question_id: str, fact: str) -> Verdict | None:
    """The verdict given for `fact`, None while none is."""
    if value is None:
        return None
    try:
        return Verdict(value)
    except ValueError:
        names = []
        for verdict in Verdict:
            names.append(verdict.value)
        raise ValueError(f"{question_id}, \"{fact}\": the verdict \"{value}\" is none of {', '.join(names)}") from None
