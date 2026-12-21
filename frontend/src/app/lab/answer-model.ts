import { AnswerRun, EvaluationRun, Layers } from '../api/evaluation';
import { runKey, sameLayers } from './layer-model';
import { MetricCatalog } from './metric-catalog';
import { atPath, metrics } from './metrics';

/** The scores the key facts give, the answers' result at a glance: the strictest first. */
export const KEY_FACT_METRICS = ['mean_correct_answer','mean_key_facts_stated','mean_no_contradiction'];

/** The pipeline whose context the answers were written from, as the retrieval's evaluation names it: without its answer model. */
export function pipelineOf(run: AnswerRun): Layers { return {...run.layers,answer:null}; }

/** The answers written from this pipeline's context, when they were recorded. */
export function answersFrom(answers: readonly AnswerRun[], layers: Layers | undefined): AnswerRun | undefined {
  return layers && answers.find(run => sameLayers(pipelineOf(run),{...layers,answer:null}));
}

/** Every score the answers have: the key facts' first, then the others in the file's order. The counts are context, left out. */
export function answerScores(answers: readonly AnswerRun[], catalog: MetricCatalog): string[] {
  const scores = metrics(answers).filter(metric => !catalog.isContext(metric));
  return [...KEY_FACT_METRICS.filter(metric => scores.includes(metric)),...scores.filter(metric => !KEY_FACT_METRICS.includes(metric))];
}

/** The two answered pipelines most often correct, by their keys: the pair to compare when none was picked. Null without two. */
export function answeredPair(answers: readonly AnswerRun[], runs: readonly EvaluationRun[]): string[] | null {
  const keys = rankedAnswers(answers).flatMap(answer => runs.filter(run => sameLayers(run.layers,pipelineOf(answer)))).map(run => runKey(run.layers));
  return keys.length < 2 ? null : keys.slice(0,2);
}

/** The answered pipelines, the most correct first. */
export function rankedAnswers(answers: readonly AnswerRun[]): AnswerRun[] {
  const score = (run: AnswerRun) => atPath(run.scores.overall,KEY_FACT_METRICS[0]) ?? -1;
  return [...answers].sort((a,b) => score(b)-score(a));
}
