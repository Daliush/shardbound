import { AnswerRun, ExtractorEvaluation, ExtractorRun, Fields, Layers, MetricDescription, Verdict } from '../api/evaluation';

/** The answers' scores described as an evaluation file describes them. */
export const ANSWER_METRICS: MetricDescription[] = [
  described('mean_citation_recall','Citation recall','share'), described('mean_key_facts_stated','Key facts stated','share'),
  described('mean_correct_answer','Correct answers','share'), described('mean_no_contradiction','No contradiction','share'),
  described('question_count','Questions','count'), described('mean_cost_dollars','Cost','dollars'),
];

export function described(path: string, name: string, display: MetricDescription['display']): MetricDescription {
  return {path,name,display,what:name + ': what',how:name + ': how',represents:name + ': why'};
}

export function answerRun(layers: Layers, correct: number, others: Fields = {}): AnswerRun {
  return {layers:{...layers,answer:'claude-haiku-5.5'},extractor:{name:'luna-6',description:'Luna'},scores:{by_category:{},overall:{question_count:72,
    mean_citation_recall:.8,mean_key_facts_stated:.9,mean_correct_answer:correct,mean_no_contradiction:.95,mean_cost_dollars:.0004,...others}}};
}

/** An extractor that read these facts, each `[label, verdict]`. */
export function extractorRun(extractor: string, facts: [Verdict,Verdict][], overall: Fields): ExtractorRun {
  return {extractor,description:extractor,scores:{overall:{fact_count:facts.length,...overall},by_category:{}},facts:facts.map(([label,verdict],index) => ({question_id:'q' + index % 2,label,verdict}))};
}

export function extractorEvaluation(runs: ExtractorRun[]): ExtractorEvaluation {
  return {dataset:{version:'v2',split:'dev'},evaluated_at:'2026-12-13T22:24:41Z',labels:{layers:{answer:'claude-haiku-5.5'}},runs,
    metrics:[described('fact_count','Facts','count'),described('mean_agreement','Agreement','share'),described('mean_cost_dollars','Cost','dollars')]};
}
