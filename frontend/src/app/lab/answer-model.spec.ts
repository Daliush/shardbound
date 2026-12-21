import { answerScores, answeredPair, answersFrom, pipelineOf, rankedAnswers } from './answer-model';
import { runKey } from './layer-model';
import { MetricCatalog } from './metric-catalog';
import { ANSWER_METRICS, answerRun } from './testing';

const WITH_REFS = answerRun({retriever:'bm25',expand:null,context:'top10-plus-named-cards-refs'},.72);
const WITHOUT = answerRun({retriever:'bm25',expand:null,context:'top10-plus-named-cards'},.66);

describe('Answers', () => {
  it('are found by the pipeline they were written from, whatever model wrote them and whatever step it leaves out', () => {
    expect(answersFrom([WITHOUT,WITH_REFS],{retriever:'bm25',context:'top10-plus-named-cards-refs',answer:null})).toBe(WITH_REFS);
    expect(answersFrom([WITHOUT,WITH_REFS],{retriever:'bm25',context:null,answer:null})).toBeUndefined();
    expect(answersFrom([WITHOUT],undefined)).toBeUndefined();
    expect(pipelineOf(WITHOUT)).toEqual({retriever:'bm25',expand:null,context:'top10-plus-named-cards',answer:null});
  });
  it('list the key facts scores first, then the others, never a count', () => {
    expect(answerScores([WITH_REFS],MetricCatalog.fromEvaluation({metrics:ANSWER_METRICS}))).toEqual([
      'mean_correct_answer','mean_key_facts_stated','mean_no_contradiction','mean_citation_recall','mean_cost_dollars']);
  });
  it('rank the most correct first', () => {
    expect(rankedAnswers([WITHOUT,WITH_REFS])).toEqual([WITH_REFS,WITHOUT]);
  });
  it('give the pair to compare first, among the pipelines the report has, and none with a single one', () => {
    const runs = [WITHOUT,WITH_REFS].map(run => ({layers:pipelineOf(run),scores:run.scores,questions:[]}));
    expect(answeredPair([WITHOUT,WITH_REFS],runs)).toEqual([runKey(runs[1].layers),runKey(runs[0].layers)]);
    expect(answeredPair([WITHOUT,WITH_REFS],runs.slice(1))).toBeNull();
  });
});
