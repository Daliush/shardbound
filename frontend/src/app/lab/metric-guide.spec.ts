import { TestBed } from '@angular/core/testing';
import { Evaluation, EvaluationRun, MetricDescription } from '../api/evaluation';
import { MetricCatalog } from './metric-catalog';
import { MetricGuide } from './metric-guide';
import { anchorOf, buildAnswerGuide, buildGuide, findLeader } from './metric-guide-model';
import { ANSWER_METRICS, answerRun } from './testing';

function described(path: string, name: string, display: MetricDescription['display']): MetricDescription {
  return {path,name,display,what:name + ' does this.',how:name + ' is computed so.',represents:name + ' stands for that.'};
}
const METRICS = [described('mean_context_recall','Context recall','share'),described('mean_recall_at.10','Recall@10','share'),described('mean_binary_ndcg_at.10','Binary nDCG@10','score'),
  described('latency_p95_seconds','Latency p95','seconds'),described('question_count','Questions','count'),
  described('mean_candidate_count','Candidates','count'),described('mean_recall_curve','Recall curve','share')];
function run(retriever: string, recall: number, ndcg: number, candidates: number, seconds: number, rerank: string | null = null): EvaluationRun {
  return {layers:{retriever,rerank,answer:null},questions:[],scores:{by_category:{},overall:{mean_context_recall:recall,mean_recall_at:{'10':recall},mean_binary_ndcg_at:{'10':ndcg},
    latency_p95_seconds:seconds,question_count:61,mean_candidate_count:candidates,mean_recall_curve:[recall/2,recall,recall]}}};
}
const RUNS = [run('random',.089,.056,191,0),run('bm25',.533,.5,191,.01),run('rrf-bm25-dense',.727,.623,41.3,1.27,'minilm-l6')];
function evaluation(metrics?: MetricDescription[]): Evaluation {
  return {dataset:{version:'v2',split:'dev'},evaluated_at:'2026-10-22T12:49:42Z',code:'6b39e1f',...(metrics ? {metrics} : {}),runs:RUNS};
}

describe('Metric guide model', () => {
  it('groups each described score by what it is for, one decides, the others explain or time, and leaves the counts and the curve out', () => {
    const groups = buildGuide(MetricCatalog.fromEvaluation(evaluation(METRICS)),RUNS);

    expect(groups.map(group => [group.role,group.entries.map(entry => entry.description.name)])).toEqual([
      ['decides',['Context recall']],['explains',['Recall@10','Binary nDCG@10']],['speed',['Latency p95']]]);
  });
  it('samples each value on the top pipeline by context recall against the random floor, a longer bar always better', () => {
    const [decides,explains,speed] = buildGuide(MetricCatalog.fromEvaluation(evaluation(METRICS)),RUNS);

    expect(findLeader(RUNS)?.layers['rerank']).toBe('minilm-l6');
    expect(decides.entries[0].sample?.rows.map(row => [row.name,row.text,row.length])).toEqual([['Top pipeline','72.7%',.727],['Random floor','8.9%',.089]]);
    expect(explains.entries[0].sample?.leader).toBe('RRF · BM25 + dense + MiniLM-L6 cross-encoder');
    expect(speed.entries[0].better).toBe('lower');
    expect(speed.entries[0].sample?.rows.map(row => [row.text,row.length])).toEqual([['1.27 s',0],['0.00 s',1]]);
  });
  it('groups a cost apart from the times, a lower one being better', () => {
    const runs = RUNS.map(each => ({...each,scores:{...each.scores,overall:{...each.scores.overall,mean_cost_dollars:.00047}}}));
    const metrics = [...METRICS,described('mean_cost_dollars','Cost','dollars')];

    const groups = buildGuide(MetricCatalog.fromEvaluation(evaluation(metrics)),runs);

    expect(groups.map(group => group.role)).toEqual(['decides','explains','speed','cost']);
    expect(groups[3].entries[0].better).toBe('lower');
  });
  it('samples a score a context lacks on the top pipeline that has it, so that a context leading hides none', () => {
    const context: EvaluationRun = {layers:{retriever:'rrf-bm25-dense',rerank:'minilm-l6',context:'top10-plus-named-cards-refs',answer:null},questions:[],
      scores:{by_category:{},overall:{mean_context_recall:.849,mean_recall_at:{'10':.727},latency_p95_seconds:1.27,question_count:61,mean_candidate_count:19.7,mean_recall_curve:null}}};
    const runs = [...RUNS,context];

    const groups = buildGuide(MetricCatalog.fromEvaluation(evaluation(METRICS)),runs);

    expect(groups.map(group => [group.role,group.entries.map(entry => entry.description.name)])).toEqual([
      ['decides',['Context recall']],['explains',['Recall@10','Binary nDCG@10']],['speed',['Latency p95']]]);
    expect(groups[0].entries[0].sample?.leader).toContain('Top 10 + named cards + their refs');
    expect(groups[1].entries[1].sample?.leader).toBe('RRF · BM25 + dense + MiniLM-L6 cross-encoder');
  });
  it('describes nothing for an evaluation written before its values described themselves', () => {
    expect(buildGuide(MetricCatalog.fromEvaluation(evaluation()),RUNS)).toEqual([]);
  });
  it('anchors each card on its path', () => {
    expect(anchorOf('mean_binary_ndcg_at.10')).toBe('metric-mean-binary-ndcg-at-10');
  });
});

describe('Metric guide', () => {
  it('shows each metric with what it does, how it is computed and what it represents, and indexes them', async () => {
    const fixture = TestBed.createComponent(MetricGuide);
    fixture.componentRef.setInput('catalog',MetricCatalog.fromEvaluation(evaluation(METRICS)));
    fixture.componentRef.setInput('runs',RUNS);
    await fixture.whenStable();
    const host = fixture.nativeElement as HTMLElement;

    expect([...host.querySelectorAll('.metric-card h3')].map(title => title.textContent)).toEqual(
      ['Context recall','Recall@10','Binary nDCG@10','Latency p95']);
    const ndcg = host.querySelector('#metric-mean-binary-ndcg-at-10')!;
    expect(ndcg.querySelector('.card-what')?.textContent).toBe('Binary nDCG@10 does this.');
    expect([...ndcg.querySelectorAll('.facet p')].map(text => text.textContent)).toEqual(['Binary nDCG@10 is computed so.','Binary nDCG@10 stands for that.']);
    expect(ndcg.querySelector('.display-badge')?.textContent).toBe('Score · 0 to 1');
    expect(host.querySelectorAll('.rail-item')).toHaveLength(4);
  });
  it('offers the latest evaluation when the open one describes nothing', async () => {
    const fixture = TestBed.createComponent(MetricGuide);
    fixture.componentRef.setInput('catalog',MetricCatalog.fromEvaluation(evaluation()));
    let asked = false;
    fixture.componentInstance.latest.subscribe(() => asked = true);
    await fixture.whenStable();
    const button = (fixture.nativeElement as HTMLElement).querySelector<HTMLButtonElement>('.guide-empty button')!;

    button.click();

    expect(asked).toBe(true);
  });
  it('describes the scores of the answers after those of the retrieval, sampled on each answered pipeline', () => {
    const answers = [answerRun({retriever:'bm25',context:'top10-plus-named-cards'},.66),answerRun({retriever:'bm25',context:'top10-plus-named-cards-refs'},.72)];

    const groups = buildAnswerGuide(MetricCatalog.fromEvaluation({metrics:ANSWER_METRICS}),answers);

    expect(groups.map(group => group.entries.map(entry => entry.description.name))).toEqual([
      ['Correct answers','Key facts stated','No contradiction'],['Citation recall'],['Cost']]);
    expect(groups[0].entries[0].sample?.rows.map(row => [row.name,row.text])).toEqual([['Top 10 + named cards + their refs','72.0%'],['Top 10 + named cards','66.0%']]);
    expect(buildAnswerGuide(MetricCatalog.fromEvaluation({metrics:ANSWER_METRICS}),[])).toEqual([]);
  });
});
