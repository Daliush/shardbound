"""The key facts' command line, from ai/. It only reads the arguments, calls a service and prints:

uv run python -m arbiter.evaluation.key_facts label
uv run python -m arbiter.evaluation.key_facts label --answers v2/dev/2026-11-13T14-09-51Z.json
uv run python -m arbiter.evaluation.key_facts evaluate --description "Step 10: Luna 6 and Jev against the labels"
uv run python -m arbiter.evaluation.key_facts evaluate jev --description "…"   # one extractor only

`label` writes the file to label, `evals/labels/<version>/<split>/key-facts.json`: every key fact
of the answers the baseline recorded in an answers' evaluation, the newest by default, with no verdict. `evaluate` asks
each extractor for its verdict on every labeled fact, and scores the verdicts against them: Luna reads
LUNA_BASE_URL and LUNA_API_KEY, Jev JEV_KEY. Every reading is cached, so a rerun costs nothing.
"""

import argparse

from arbiter.evaluation.answer_evaluation_repository import AnswerEvaluationRepositoryFile
from arbiter.evaluation.key_facts.extractor_evaluation_json import name_evaluation
from arbiter.evaluation.key_facts.extractor_evaluation_repository import ExtractorEvaluationRepositoryFile
from arbiter.evaluation.key_facts.extractor_evaluation_service import evaluate_extractors
from arbiter.evaluation.key_facts.extractor_scores import count_answering_models
from arbiter.evaluation.key_facts.extractors.registry import list_extractor_names
from arbiter.evaluation.key_facts.fact_label_repository import KeyFactLabelRepositoryFile
from arbiter.evaluation.key_facts.labeling_service import write_labels_to_fill
from arbiter.evaluation.key_facts.report_table import format_models, format_report_table
from dataset.paths import LATEST_VERSION, repo_root


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m arbiter.evaluation.key_facts")
    commands = parser.add_subparsers(dest="command", required=True)

    label = commands.add_parser("label", help="write the file of key facts to label")
    label.add_argument("--answers", metavar="evaluation",
                       help="the answers' evaluation to label, as `v2/dev/<timestamp>.json`: the split's newest by "
                            "default")
    add_dataset_arguments(label)

    evaluate = commands.add_parser("evaluate", help="score each extractor against the labels")
    evaluate.add_argument("extractors", nargs="*", choices=list_extractor_names(), metavar="extractor",
                          help=f"the extractors to evaluate, every one by default: {', '.join(list_extractor_names())}")
    evaluate.add_argument("--description", required=True, type=refuse_blank,
                          help="why this evaluation is run, kept in its file")
    add_dataset_arguments(evaluate)

    arguments = parser.parse_args(argv)
    if arguments.command == "label":
        print_labels_to_fill(arguments)
    else:
        print_extractor_evaluation(arguments)


def add_dataset_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--version", default=LATEST_VERSION)
    parser.add_argument("--split", default="dev", choices=["dev", "test"])


def print_labels_to_fill(arguments: argparse.Namespace) -> None:
    labels = write_labels_to_fill(repo_root(), arguments.version, arguments.split, arguments.answers,
                                  AnswerEvaluationRepositoryFile(repo_root()), KeyFactLabelRepositoryFile(repo_root()))
    print(f"{labels.count_facts()} key facts of {len(labels.answers)} answers from answers/{labels.answers_evaluation}, "
          f"to label in labels/{labels.version}/{labels.split}/key-facts.json")


def print_extractor_evaluation(arguments: argparse.Namespace) -> None:
    label_repository = KeyFactLabelRepositoryFile(repo_root())
    evaluation = evaluate_extractors(arguments.extractors or list_extractor_names(), repo_root(), arguments.version,
                                     arguments.split, arguments.description, label_repository,
                                     ExtractorEvaluationRepositoryFile(repo_root()))
    for run in evaluation.runs:
        print(f"{run.extractor} on {arguments.version} {arguments.split}, {run.report.overall.fact_count} facts "
              f"labeled\n{run.description}; read by {format_models(count_answering_models(run.report.facts))}\n")
        print(format_report_table(run.report) + "\n")
    print(f"Saved as extractors/{name_evaluation(evaluation)}")


def refuse_blank(text: str) -> str:
    """The text as given, unless it says nothing: an evaluation's file keeps its description for good."""
    if not text.strip():
        raise argparse.ArgumentTypeError("say why this evaluation is run")
    return text


if __name__ == "__main__":
    main()
