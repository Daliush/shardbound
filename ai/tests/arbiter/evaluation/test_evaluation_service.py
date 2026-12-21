from arbiter.evaluation.evaluation_service import describe_run, evaluate_run
from arbiter.evaluation.key_facts.fact_reading import FactInAnswer, Verdict
from arbiter.evaluation.runs import GradingExtractor
from rag.chunks import Chunk
from rag.contexts.named_cards.named_cards_context import NamedCardsContext
from rag.evaluation.runs import Layers
from rag.pipeline import Pipeline
from tests.arbiter.evaluation.answer_key_examples import ASH_WARDEN, RAMPAGE
from tests.arbiter.evaluation.key_facts.fakes import SCRIPTED_PRICE as EXTRACTOR_PRICE
from tests.arbiter.evaluation.key_facts.fakes import ScriptedExtractor
from tests.arbiter.generation.scripted_generator import SCRIPTED_PRICE, VALID_REPLY, ScriptedGenerator
from tests.rag.retrievers.fixed_ranking import FixedRanking

CHUNKS = [Chunk("8.2", "rule", None, "[8. Effects] **Destroy**: board to graveyard.", (), "r", "h"),
          Chunk("ember.ash-warden", "card", "Ash Warden", "Ash Warden: Ember unit.", ("11.1.1",), "c", "h")]
PIPELINE_LAYERS = Layers(retriever="fixed", rerank="minilm-l6", context="named-cards")
REFUSAL = '{"answer": "The context does not say.", "citations": [], "answerable": false}'
NOT_AN_ANSWER = "Ash Warden is destroyed."
STATED_BUT_THE_ECHO = [Verdict.STATES, Verdict.STATES, Verdict.NOT_MENTIONED, Verdict.STATES]


def build_pipeline() -> Pipeline:
    return Pipeline([FixedRanking(["8.2"])], NamedCardsContext("named-cards", CHUNKS, follow_refs=False), CHUNKS)


def test_asks_the_arbiter_every_question_from_its_pipeline_s_context_and_scores_each_answer():
    generator = ScriptedGenerator([VALID_REPLY, REFUSAL], name="scripted")

    run = evaluate_run(PIPELINE_LAYERS, build_pipeline(), generator, ScriptedExtractor(STATED_BUT_THE_ECHO),
                       [ASH_WARDEN, RAMPAGE])

    assert len(generator.prompts) == 2
    assert '<card id="ember.ash-warden">' in generator.prompts[0].user, "the card the question names joins the 10"
    questions = run.report.questions
    assert questions[0].context_ids == ["8.2", "ember.ash-warden"]
    assert questions[0].metric_values["citation_recall"] == 1 / 7
    assert questions[1].metric_values["correct_refusal"] == 1.0
    assert run.report.overall.question_count == 2


def test_the_extractor_reads_each_key_fact_of_the_question_in_its_answer_and_the_key_facts_metrics_score_them():
    extractor = ScriptedExtractor(STATED_BUT_THE_ECHO)

    run = evaluate_run(PIPELINE_LAYERS, build_pipeline(), ScriptedGenerator([VALID_REPLY]), extractor, [ASH_WARDEN])

    expected = []
    for fact in ASH_WARDEN.key_facts:
        expected.append(FactInAnswer(ASH_WARDEN.question, "Ash Warden is destroyed.", fact))
    assert extractor.facts == expected
    result = run.report.questions[0]
    assert result.key_facts[2].fact == "Ash Warden died: Cinder Bite echoes at 50%."
    assert result.key_facts[2].reading.verdict == Verdict.NOT_MENTIONED
    assert result.key_facts[0].cost_dollars == EXTRACTOR_PRICE.cost_of(result.key_facts[0].reading.usage)
    assert result.metric_values["key_facts_stated"] == 3 / 4
    assert result.metric_values["correct_answer"] == 0.0
    assert result.metric_values["no_contradiction"] == 1.0


def test_reads_a_refusal_like_any_answer_since_the_player_gets_its_text():
    extractor = ScriptedExtractor([Verdict.NOT_MENTIONED] * 4)

    run = evaluate_run(PIPELINE_LAYERS, build_pipeline(), ScriptedGenerator([REFUSAL]), extractor, [ASH_WARDEN])

    assert extractor.facts[0].answer == "The context does not say."
    assert run.report.questions[0].metric_values["key_facts_stated"] == 0.0


def test_reads_nothing_without_an_answer_nor_for_a_question_with_no_key_fact():
    extractor = ScriptedExtractor([])
    generator = ScriptedGenerator([NOT_AN_ANSWER, NOT_AN_ANSWER, REFUSAL])

    run = evaluate_run(PIPELINE_LAYERS, build_pipeline(), generator, extractor, [ASH_WARDEN, RAMPAGE])

    assert extractor.facts == []
    assert run.report.questions[0].key_facts is None
    assert run.report.questions[0].metric_values["key_facts_stated"] == 0.0
    assert run.report.questions[1].key_facts == []
    assert run.report.questions[1].metric_values["key_facts_stated"] is None


def test_names_the_run_by_the_pipeline_s_layers_and_the_generator_and_extractor_with_their_settings_and_price():
    run = evaluate_run(PIPELINE_LAYERS, build_pipeline(), ScriptedGenerator([VALID_REPLY]),
                       ScriptedExtractor(STATED_BUT_THE_ECHO), [ASH_WARDEN])

    assert run.layers == Layers(retriever="fixed", rerank="minilm-l6", context="named-cards", answer="scripted")
    assert run.description == "The context of fixed + minilm-l6 + named-cards; then scripted replies"
    assert run.generator_settings == {"model": "scripted"}
    assert run.price == SCRIPTED_PRICE
    assert run.extractor == GradingExtractor("scripted", "scripted verdicts", {"model": "scripted"}, EXTRACTOR_PRICE)


def test_describes_the_pipeline_by_the_techniques_it_does_not_skip():
    layers = Layers(retriever="rrf-bm25-dense", rerank="minilm-l6", context="top10-plus-named-cards")

    assert describe_run(layers, ScriptedGenerator([])) == ("The context of rrf-bm25-dense + minilm-l6 + "
                                                          "top10-plus-named-cards; then scripted replies")
