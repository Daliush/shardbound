"""
An evaluation of the extractors as JSON, in the shape of an answers' evaluation: the metrics described, then each run
with its extractor, its scores and its facts, each with the label's verdict and the extractor's.

{"dataset": {"version": "v2", "split": "dev"}, "evaluated_at": "2026-12-12T18:04:11Z", "code": "44fb223",
 "description": "Step 10: Luna 6 and Jev against the labels",
 "labels": {"answers_evaluation": "v2/dev/2026-11-13T14-09-51Z.json", "layers": {…, "answer": "claude-haiku-5.5"}},
 "metrics": [{"path": "mean_agreement", "name": "Agreement", "display": "share", "what": …}, …],
 "runs": [{"extractor": "luna-6", "description": "Luna (gpt-6-luna, reasoning effort low), …",
           "settings": {"model": "gpt-6-luna", …}, "price": {"input_per_million": 0.1, "output_per_million": 0.5},
           "models": {"gpt-6-luna": 156},
           "scores": {"overall": {"fact_count": 156, "mean_agreement": 0.94, "scored_agreement": 156, …},
                      "by_category": {…}},
           "facts": [{"question_id": …, "category": …, "fact": "Ash Warden is destroyed.", "label": "states",
                      "verdict": "states", "confidence": null, "model": "gpt-6-luna", "agreement": 1.0, …}]}]}
"""

import json
from dataclasses import asdict

from arbiter.evaluation.key_facts.extractor_scores import ExtractorScores, FactResult, count_answering_models
from arbiter.evaluation.key_facts.runs import ExtractorEvaluation
from rag.evaluation.evaluation_json import convert_metric_descriptions


def convert_evaluation_to_json(evaluation: ExtractorEvaluation) -> str:
    runs = []
    for run in evaluation.runs:
        by_category = {}
        for category, scores in run.report.by_category.items():
            by_category[category] = convert_scores(scores)
        facts = []
        for result in run.report.facts:
            facts.append(convert_fact_result(result))
        runs.append({"extractor": run.extractor,
                     "description": run.description,
                     "settings": run.settings,
                     "price": asdict(run.price),
                     "models": count_answering_models(run.report.facts),
                     "scores": {"overall": convert_scores(run.report.overall), "by_category": by_category},
                     "facts": facts})
    document = {"dataset": {"version": evaluation.version, "split": evaluation.split},
                "evaluated_at": evaluation.evaluated_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "code": evaluation.code_commit,
                "description": evaluation.description,
                "labels": {"answers_evaluation": evaluation.answers_evaluation,
                           "layers": asdict(evaluation.answers_layers)},
                "metrics": convert_metric_descriptions(evaluation.metrics),
                "runs": runs}
    return json.dumps(document, indent=1, ensure_ascii=False) + "\n"


def convert_scores(scores: ExtractorScores) -> dict:
    """The scores of a group: each metric's mean under `mean_` and its key, how many facts it scored under `scored_`,
    then the group's own values."""
    document = {"fact_count": scores.fact_count}
    for key, mean in scores.metric_means.items():
        document[f"mean_{key}"] = mean
    for key, count in scores.metric_counts.items():
        document[f"scored_{key}"] = count
    document["mean_input_tokens"] = scores.mean_input_tokens
    document["mean_output_tokens"] = scores.mean_output_tokens
    document["mean_cost_dollars"] = scores.mean_cost_dollars
    document["latency_p50_seconds"] = scores.latency_p50_seconds
    document["latency_p95_seconds"] = scores.latency_p95_seconds
    return document


def convert_fact_result(result: FactResult) -> dict:
    """A fact's result: the fact, the label's verdict and the extractor's, then each metric's value under its
    key, null when it does not apply, then what the reading cost."""
    document = {"question_id": result.question_id,
                "category": result.category,
                "fact": result.fact,
                "label": result.label.value,
                "verdict": result.reading.verdict.value,
                "confidence": result.reading.confidence,
                "model": result.reading.model}
    document.update(result.metric_values)
    document["input_tokens"] = result.reading.usage.input_tokens
    document["output_tokens"] = result.reading.usage.output_tokens
    document["cost_dollars"] = result.cost_dollars
    document["seconds"] = result.reading.seconds
    return document


def name_evaluation(evaluation: ExtractorEvaluation) -> str:
    """`v2/dev/2026-12-12T18-04-11Z.json`: where any storage keeps it. The names of a split sort by time."""
    return f"{evaluation.version}/{evaluation.split}/{evaluation.evaluated_at.strftime('%Y-%m-%dT%H-%M-%SZ')}.json"
