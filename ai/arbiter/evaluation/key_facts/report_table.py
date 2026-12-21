"""A report of an extractor as a Markdown table: one row for all the facts, then one per category of questions."""

from arbiter.evaluation.key_facts.extractor_metrics import EXTRACTOR_METRICS
from arbiter.evaluation.key_facts.extractor_scores import ExtractorReport, ExtractorScores
from arbiter.evaluation.report_table import format_share


def format_report_table(report: ExtractorReport) -> str:
    titles = ["Questions", "Facts"]
    for metric in EXTRACTOR_METRICS:
        titles.append(metric.description.name)
    titles += ["Tokens in", "Tokens out", "Cost", "Latency p50"]
    header = "| " + " | ".join(titles) + " |"
    separator = "|---|" + "---:|" * (len(titles) - 1)
    rows = [format_row("all", report.overall)]
    for category, scores in report.by_category.items():
        rows.append(format_row(category, scores))
    return "\n".join([header, separator, *rows])


def format_models(counts: dict[str, int]) -> str:
    """jev-1.14.0 (150), jev-1.15.0 (6): the models that read the facts, with how many each read."""
    parts = []
    for model, count in counts.items():
        parts.append(f"{model} ({count})")
    return ", ".join(parts)


def format_row(label: str, scores: ExtractorScores) -> str:
    cells = [label, str(scores.fact_count)]
    for metric in EXTRACTOR_METRICS:
        cells.append(format_share(scores.metric_means[metric.key], scores.metric_counts[metric.key]))
    cells += [f"{scores.mean_input_tokens:.0f}", f"{scores.mean_output_tokens:.0f}",
              f"${scores.mean_cost_dollars:.6f}", f"{scores.latency_p50_seconds:.2f} s"]
    return "| " + " | ".join(cells) + " |"
