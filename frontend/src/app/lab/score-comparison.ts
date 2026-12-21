import { Component, computed, input } from '@angular/core';
import { Fields } from '../api/evaluation';
import { MetricCatalog } from './metric-catalog';
import { atPath } from './metrics';
import { RollingNumber } from './rolling-number';

/** One of the two compared: its name, the short one a row says who wins with, and its scores. */
export interface Contender { name: string; short: string; scores: Fields; }

/**
 * Two sets of scores side by side, one metric a row: each value over a bar that is longer when it is better, then the
 * difference and who it favors. Two values that read the same are tied, whatever the digits not shown.
 * The first contender takes `--contender-0`, the second `--contender-1`.
 */
@Component({
  selector:'app-score-comparison', imports:[RollingNumber],
  templateUrl:'./score-comparison.html', styleUrl:'./score-comparison.css',
})
export class ScoreComparison {
  readonly catalog = input.required<MetricCatalog>();
  readonly contenders = input.required<readonly Contender[]>();
  readonly metrics = input.required<readonly string[]>();
  /** Every set of scores the bars are drawn to the scale of; the two compared alone by default. */
  readonly scale = input<readonly Fields[]>([]);
  protected readonly rows = computed(() => {
    const catalog = this.catalog(), contenders = this.contenders(), scale = this.scale().length ? this.scale() : contenders.map(contender => contender.scores);
    return this.metrics().map(metric => {
      const ceiling = catalog.ceiling(metric,scale.map(scores => atPath(scores,metric)));
      const values = contenders.map(contender => atPath(contender.scores,metric)), texts = values.map(value => catalog.format(metric,value));
      const delta = values[0] === null || values[1] === null ? null : texts[0] === texts[1] ? 0 : values[0]-values[1];
      return {metric,name:catalog.name(metric),what:catalog.description(metric)?.what ?? '',
        better:catalog.isContext(metric) ? null : catalog.lowerIsBetter(metric) ? 'lower' as const : 'higher' as const,
        cells:values.map((value,index) => ({name:contenders[index].name,value,text:texts[index],width:catalog.barLength(metric,value,ceiling)*100})),
        delta:this.deltaText(metric,delta),winner:this.winner(metric,delta),verdict:this.verdict(metric,delta)};
    });
  });

  private verdict(metric: string, delta: number | null): string {
    if (this.catalog().isContext(metric)) return 'Size, not a score';
    if (delta === null) return 'Scored on one only';
    const winner = this.winner(metric,delta);
    return winner === null ? 'Even' : this.contenders()[winner].short + ' is better';
  }
  private deltaText(metric: string, delta: number | null): string {
    if (delta === null) return '—';
    if (delta === 0) return 'Tied';
    return (delta > 0 ? '+' : '−') + (this.catalog().isShare(metric) ? (Math.abs(delta)*100).toFixed(1) + ' pp' : this.catalog().format(metric,Math.abs(delta)));
  }
  /** Which of the two the difference favors, 0 or 1; null when neither does. */
  private winner(metric: string, delta: number | null): 0 | 1 | null {
    if (this.catalog().isContext(metric) || delta === null || delta === 0) return null;
    return (this.catalog().lowerIsBetter(metric) ? -delta : delta) > 0 ? 0 : 1;
  }
}
