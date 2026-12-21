import { TestBed } from '@angular/core/testing';
import { ExtractorEvaluation, Verdict } from '../api/evaluation';
import { buildGraders } from './grader-model';
import { GraderPage } from './grader-page';
import { extractorEvaluation, extractorRun } from './testing';

const JEV: [Verdict,Verdict][] = [['not_mentioned','states'],['states','states'],['contradicts','states'],['states','not_mentioned']];
const LUNA: [Verdict,Verdict][] = [['not_mentioned','states'],['states','states'],['contradicts','contradicts'],['states','states']];
const EVALUATION = extractorEvaluation([extractorRun('jev',JEV,{mean_agreement:.25,mean_cost_dollars:.00002}),extractorRun('luna-6',LUNA,{mean_agreement:.75,mean_cost_dollars:.00005})]);

function render(evaluation: ExtractorEvaluation | null) {
  const fixture = TestBed.createComponent(GraderPage);
  fixture.componentRef.setInput('evaluation',evaluation); fixture.componentRef.setInput('chosen','luna-6');
  fixture.detectChanges();
  return fixture;
}

describe('Graders', () => {
  it('puts the one chosen first and sorts what each read: right, then the mistakes', () => {
    const [luna,jev] = buildGraders(EVALUATION,'luna-6');
    expect([luna.name,luna.chosen,luna.readings]).toEqual(['Luna 6',true,['right','right','right','inflated']]);
    expect([jev.name,jev.chosen,jev.counts]).toEqual(['Jev',false,{right:1,inflated:2,other:1}]);
    expect(luna.totalCost).toBeCloseTo(.0002);
  });
  it('draws a square per fact, says why the one chosen grades, and compares every score', () => {
    const page = render(EVALUATION).nativeElement as HTMLElement;
    expect(page.querySelectorAll('.grader')).toHaveLength(2);
    expect(page.querySelector('.grader.chosen h2')?.textContent).toBe('Luna 6');
    expect(page.querySelector('.grader.chosen .facts')?.children).toHaveLength(4);
    expect(page.querySelector('.why')?.textContent).toContain('Luna 6 made it 1 times, Jev 2.');
    expect([...page.querySelectorAll('.caption strong')].map(name => name.textContent)).toEqual(['Agreement','Cost']);
    expect(page.querySelector('.source')?.textContent).toContain('4 key facts come from 2 answers by Claude Haiku 5.5');
  });
  it('offers the development split when the graders were not compared on this one', () => {
    const fixture = render(null), asked = vi.fn();
    fixture.componentInstance.development.subscribe(asked);
    (fixture.nativeElement as HTMLElement).querySelector('button')!.click();
    expect(asked).toHaveBeenCalled();
  });
});
