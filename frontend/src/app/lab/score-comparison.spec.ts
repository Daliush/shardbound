import { TestBed } from '@angular/core/testing';
import { Fields } from '../api/evaluation';
import { MetricCatalog } from './metric-catalog';
import { ScoreComparison } from './score-comparison';
import { ANSWER_METRICS } from './testing';

function deltas(a: Fields, b: Fields, metric: string): string[] {
  const fixture = TestBed.createComponent(ScoreComparison);
  fixture.componentRef.setInput('catalog',MetricCatalog.fromEvaluation({metrics:ANSWER_METRICS}));
  fixture.componentRef.setInput('contenders',[{name:'Pipeline A',short:'A',scores:a},{name:'Pipeline B',short:'B',scores:b}]);
  fixture.componentRef.setInput('metrics',[metric]);
  fixture.detectChanges();
  const delta = (fixture.nativeElement as HTMLElement).querySelector('.delta')!;
  return [delta.querySelector('.sr-only')!.nextSibling!.textContent!.trim(),delta.querySelector('small')!.textContent!,delta.className.replace('delta','').trim()];
}

describe('ScoreComparison', () => {
  it('says which side the difference favors, a higher share or a lower cost', () => {
    expect(deltas({mean_correct_answer:.72},{mean_correct_answer:.66},'mean_correct_answer')).toEqual(['+6.0 pp','A is better','favors-a']);
    expect(deltas({mean_cost_dollars:.0004},{mean_cost_dollars:.0003},'mean_cost_dollars')).toEqual(['+$0.00010','B is better','favors-b']);
  });
  it('favors neither when they tie, when one was not scored, or for a count', () => {
    expect(deltas({mean_correct_answer:.72},{mean_correct_answer:.72},'mean_correct_answer')).toEqual(['Tied','Even','']);
    expect(deltas({mean_correct_answer:.72001},{mean_correct_answer:.72},'mean_correct_answer')).toEqual(['Tied','Even','']);
    expect(deltas({mean_correct_answer:.72},{},'mean_correct_answer')).toEqual(['—','Scored on one only','']);
    expect(deltas({question_count:72},{question_count:61},'question_count')).toEqual(['+11','Size, not a score','']);
  });
});
