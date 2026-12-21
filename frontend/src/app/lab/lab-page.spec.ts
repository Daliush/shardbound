import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { LabPage } from './lab-page';
import { ANSWER_METRICS, answerRun } from './testing';
function navButton(host: HTMLElement, label: string, nav = '.lab-nav'): HTMLButtonElement {
  return [...host.querySelectorAll<HTMLButtonElement>(nav + ' button')].find(button => button.textContent?.trim() === label)!;
}
describe('LabPage loading', () => {
  beforeEach(() => TestBed.configureTestingModule({imports:[LabPage],providers:[provideHttpClient(),provideHttpClientTesting(),provideRouter([])]}));
  it('uses test when evaluated and reads the chosen report through existing endpoints', async () => {
    const fixture = TestBed.createComponent(LabPage); await fixture.whenStable();
    const http = TestBed.inject(HttpTestingController);
    http.expectOne('/api/evaluations/v2/dev').flush(['old']);
    http.expectOne('/api/evaluations/v2/test').flush(['new']);
    await fixture.whenStable();
    await vi.waitFor(() => http.expectOne('/api/answer-evaluations/v2/test').flush([]));
    await vi.waitFor(() => http.expectOne('/api/evaluations/v2/test/new').flush({dataset:{version:'v2',split:'test'},evaluated_at:'2026-10-14T22:20:30Z',code:'abc',runs:[]}));
    await fixture.whenStable();
    await vi.waitFor(async () => { await fixture.whenStable(); expect(fixture.nativeElement.textContent).toContain('No combinations in this report.'); });
  });
  it('shows a genuine empty state for an unevaluated split', async () => {
    const fixture = TestBed.createComponent(LabPage); await fixture.whenStable();
    const http = TestBed.inject(HttpTestingController);
    http.expectOne('/api/evaluations/v2/dev').flush([]);
    http.expectOne('/api/evaluations/v2/test').flush([]);
    await fixture.whenStable();
    await vi.waitFor(() => expect(fixture.nativeElement.textContent).toContain('Not evaluated yet.'));
  });
  it('shows the actual compared names after asynchronous loading and changes views without requesting the report again', async () => {
    const fixture = TestBed.createComponent(LabPage); await fixture.whenStable();
    const http = TestBed.inject(HttpTestingController);
    http.expectOne('/api/evaluations/v2/dev').flush(['new']);
    http.expectOne('/api/evaluations/v2/test').flush([]);
    await fixture.whenStable();
    await vi.waitFor(() => http.expectOne('/api/evaluations/v2/dev/new').flush({dataset:{version:'v2',split:'dev'},evaluated_at:'2026-10-14T22:20:30Z',code:'abc',runs:[
      {layers:{retriever:'random',answer:null},scores:{overall:{mean_recall_at:{'10':.1},mean_recall_curve:[.1]},by_category:{}},questions:[]},
      {layers:{retriever:'bm25',answer:null},scores:{overall:{mean_recall_at:{'10':.5},mean_recall_curve:[.5]},by_category:{}},questions:[]},
      {layers:{retriever:'dense-qwen3-0.6b',answer:null},scores:{overall:{mean_recall_at:{'10':.8},mean_recall_curve:[.8]},by_category:{}},questions:[]},
    ]}));
    http.expectOne('/api/answer-evaluations/v2/dev').flush([]);
    await vi.waitFor(async () => { await fixture.whenStable(); expect(fixture.nativeElement.querySelector('.leaderboard')).not.toBeNull(); });
    http.expectOne('/api/datasets/v2/dev').flush('{"id":"q","category":"rule","question":"How many HP?","answerable":true,"key_facts":[],"citations":[],"cards":[]}\n');
    http.expectOne('/api/extractor-evaluations/v2/dev').flush([]);
    await fixture.whenStable();
    expect([fixture.nativeElement.querySelector('app-pipeline-film'),fixture.nativeElement.querySelector('.how')]).toEqual([null,null]);
    navButton(fixture.nativeElement,'Compare').click();
    await vi.waitFor(async () => { await fixture.whenStable(); expect(fixture.nativeElement.querySelector('.comparison-picker')).not.toBeNull(); });
    const selects = fixture.nativeElement.querySelectorAll('.comparison-picker select') as NodeListOf<HTMLSelectElement>;
    expect(selects[0].selectedOptions[0].textContent).toContain('Qwen3');
    expect(selects[1].selectedOptions[0].textContent).toBe('BM25');
    navButton(fixture.nativeElement,'Explore').click();
    await vi.waitFor(async () => { await fixture.whenStable(); expect(fixture.nativeElement.querySelector('app-metric-guide')).not.toBeNull(); });
    navButton(fixture.nativeElement,'All metrics','.explore-nav').click();
    await vi.waitFor(async () => { await fixture.whenStable(); expect(fixture.nativeElement.querySelector('app-metrics-graph')).not.toBeNull(); });
    http.match('/api/cards').forEach(request => request.flush([]));
    http.verify();
  });
  it('opens Compare on the two pipelines whose answers were recorded, and still shows the answers of one alone', async () => {
    const run = (retriever: string, recall: number) => ({layers:{retriever,answer:null},scores:{overall:{mean_context_recall:recall,mean_recall_at:{'10':recall}},by_category:{}},questions:[]});
    const fixture = TestBed.createComponent(LabPage); await fixture.whenStable();
    const http = TestBed.inject(HttpTestingController), host = fixture.nativeElement as HTMLElement;
    http.expectOne('/api/evaluations/v2/dev').flush(['new']);
    http.expectOne('/api/evaluations/v2/test').flush([]);
    await fixture.whenStable();
    await vi.waitFor(() => http.expectOne('/api/evaluations/v2/dev/new').flush({dataset:{version:'v2',split:'dev'},evaluated_at:'2026-10-14T22:20:30Z',code:'abc',
      runs:[run('bm25',.5),run('dense-qwen3-0.6b',.8),run('rrf-bm25-dense',.7)]}));
    http.expectOne('/api/answer-evaluations/v2/dev').flush(['answers']);
    http.expectOne('/api/answer-evaluations/v2/dev/answers').flush({metrics:ANSWER_METRICS,runs:[answerRun({retriever:'bm25'},.6),answerRun({retriever:'dense-qwen3-0.6b'},.7)]});
    await vi.waitFor(async () => { await fixture.whenStable(); expect(host.querySelector('.leaderboard')).not.toBeNull(); });
    const answers = () => host.querySelector('#compared-answers')?.parentElement;
    const shares = () => [...answers()!.querySelectorAll('.row[aria-label="Correct answers"] app-rolling-number .sr-only')].map(text => text.textContent);

    navButton(host,'Compare').click();
    await vi.waitFor(async () => { await fixture.whenStable(); expect(answers()?.textContent).toContain('Correct answers'); });
    expect(shares()).toEqual(['70.0%','60.0%']);
    expect(answers()!.querySelector('summary')?.textContent).toContain('2 more scores');

    const second = host.querySelectorAll<HTMLSelectElement>('.comparison-picker select')[1];
    second.value = [...second.options].find(option => option.textContent === 'RRF · BM25 + dense')!.value; second.dispatchEvent(new Event('change'));
    await vi.waitFor(async () => { await fixture.whenStable(); expect(answers()?.textContent).toContain('No answers were recorded for pipeline B.'); });
    expect(shares()).toEqual(['70.0%','—']);

    answers()!.querySelector<HTMLButtonElement>('.answers-hint button')!.click();
    await vi.waitFor(async () => { await fixture.whenStable(); expect(shares()).toEqual(['70.0%','60.0%']); });
  });
});
