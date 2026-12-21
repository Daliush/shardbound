import { Component, computed, input, output } from '@angular/core';
import { ExtractorEvaluation } from '../api/evaluation';
import { buildGraders } from './grader-model';
import { MetricCatalog } from './metric-catalog';
import { atPath, metrics } from './metrics';
import { variantName } from './presentation';
import { ScoreComparison } from './score-comparison';

/**
 * Why one model grades the answers and not the other: each fact both read is a square, right or wrong against the
 * reference, then every score of the two side by side.
 */
@Component({
  selector:'app-grader-page', imports:[ScoreComparison],
  templateUrl:'./grader-page.html', styleUrl:'./grader-page.css',
})
export class GraderPage {
  readonly evaluation = input<ExtractorEvaluation | null>(null);
  /** The name of the extractor that grades the answers. */
  readonly chosen = input('');
  /** Asked from a split the graders were never compared on. */
  readonly development = output<void>();
  protected readonly graders = computed(() => buildGraders(this.evaluation(),this.chosen()));
  protected readonly catalog = computed(() => MetricCatalog.fromEvaluation(this.evaluation()));
  protected readonly scores = computed(() => metrics(this.graders().map(grader => ({layers:{},scores:grader.run.scores}))).filter(metric => !this.catalog().isContext(metric)));
  protected readonly contenders = computed(() => this.graders().slice(0,2).map(grader => ({name:grader.name,short:grader.name,scores:grader.run.scores.overall})));
  protected readonly answerCount = computed(() => new Set(this.graders()[0]?.run.facts.map(fact => fact.question_id)).size);
  protected readonly answerModel = computed(() => variantName(this.evaluation()?.labels.layers['answer'] ?? null));

  protected score(index: number, metric: string): string { return this.catalog().format(metric,atPath(this.graders()[index].run.scores.overall,metric)); }
  protected dollars(value: number | null): string { return this.catalog().format('mean_cost_dollars',value); }
}
