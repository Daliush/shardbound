import { AnswerRun, EvaluationRun, MetricDescription } from '../api/evaluation';
import { KEY_FACT_METRICS, answerScores, rankedAnswers } from './answer-model';
import { isFloor } from './layer-model';
import { MetricCatalog } from './metric-catalog';
import { DECISION_METRIC, atPath } from './metrics';
import { pipelineName, runColor, variantName } from './presentation';

/** What a value is for: one decides, some explain the winner, the latency says how long, the cost how much. The rest is context, which the guide leaves out. */
export type MetricRole = 'decides' | 'explains' | 'speed' | 'cost' | 'context';
/** What a score of the answers says: whether they are right, whether they cite and refuse as they must, what they take. */
type AnswerRole = 'right' | 'sources' | 'serving';
type ShownRole = Exclude<MetricRole,'context'> | AnswerRole;
export interface SampleRow { name: string; color: string; text: string; /** The bar's length, from 0 to 1, longer for a better value. */ length: number; floor: boolean; }
/** The value in the evaluation open: the top pipeline against the random floor, or the answers from each context, as bars, or one number when they tie. */
export interface MetricSample { kind: 'bars' | 'single'; /** The top pipeline's name, written once; empty for the answers. */ leader: string; rows: SampleRow[]; }
export interface GuideEntry { description: MetricDescription; role: ShownRole; anchor: string; better: 'higher' | 'lower'; sample: MetricSample | null; }
export interface GuideGroup { role: ShownRole; title: string; summary: string; entries: GuideEntry[]; }

const GROUPS: Record<ShownRole,{title: string; summary: string}> = {
  decides:{title:'Decides',summary:'The one score we use to pick a pipeline: what the prompt would hold.'},
  explains:{title:'Explains',summary:"They help explain why a pipeline wins or loses. They don't pick the winner."},
  speed:{title:'Speed',summary:'How long a question takes. Lower is better.'},
  cost:{title:'Cost',summary:'What a question costs. Lower is better.'},
  right:{title:'Right answers',summary:'What the answers say, read fact by fact.'},
  sources:{title:'Sources and refusals',summary:'What the answers cite and refuse, checked by code.'},
  serving:{title:'Answer cost and speed',summary:'What an answer takes. Lower is better.'},
};
const ROLES: Exclude<MetricRole,'context'>[] = ['decides','explains','speed','cost'];
const ANSWER_ROLES: AnswerRole[] = ['right','sources','serving'];

/**
 * Every described score of the evaluation, grouped by what it is for, each with its value in this evaluation; counts
 * and the curve are left out. Each is sampled on the top pipeline among those that have it: a context has no Recall@20.
 */
export function buildGuide(catalog: MetricCatalog, runs: EvaluationRun[]): GuideGroup[] {
  const floor = runs.find(isFloor);
  const entries = catalog.descriptions.flatMap(description => {
    const scored = runs.filter(run => atPath(run.scores.overall,description.path) !== null), leader = findLeader(scored);
    const role = findRole(catalog,description,runs.length > 0 && !scored.length);
    return role === 'context' ? [] : [{description,role,anchor:anchorOf(description.path),better:catalog.lowerIsBetter(description.path) ? 'lower' as const : 'higher' as const,
      sample:sampleOf(catalog,description,leader,floor)}];
  });
  return ROLES.flatMap(role => {
    const grouped = entries.filter(entry => entry.role === role);
    return grouped.length ? [{role,...GROUPS[role],entries:grouped}] : [];
  });
}

/** Every score of the answers, grouped by what it says, each with its value for the answers written from each context. */
export function buildAnswerGuide(catalog: MetricCatalog, answers: AnswerRun[]): GuideGroup[] {
  const entries = answerScores(answers,catalog).flatMap(path => {
    const description = catalog.description(path);
    return description ? [{description,role:answerRole(catalog,path),anchor:anchorOf('answers-' + path),better:catalog.lowerIsBetter(path) ? 'lower' as const : 'higher' as const,
      sample:sampleOfAnswers(catalog,path,answers)}] : [];
  });
  return ANSWER_ROLES.flatMap(role => {
    const grouped = entries.filter(entry => entry.role === role);
    return grouped.length ? [{role,...GROUPS[role],entries:grouped}] : [];
  });
}

export function anchorOf(path: string): string { return 'metric-' + path.replace(/[^a-z0-9]+/gi,'-').toLowerCase(); }

/** The best pipeline by the decision metric, the random floor left out. */
export function findLeader(runs: EvaluationRun[]): EvaluationRun | undefined {
  let leader: EvaluationRun | undefined, best = -Infinity;
  for (const run of runs) {
    const value = atPath(run.scores.overall,DECISION_METRIC);
    if (!isFloor(run) && value !== null && value > best) { leader = run; best = value; }
  }
  return leader;
}

function findRole(catalog: MetricCatalog, description: MetricDescription, unscored: boolean): MetricRole {
  if (description.path === DECISION_METRIC) return 'decides';
  if (catalog.isContext(description.path) || unscored) return 'context';
  if (catalog.isTime(description.path)) return 'speed';
  return catalog.isCost(description.path) ? 'cost' : 'explains';
}

function sampleOf(catalog: MetricCatalog, description: MetricDescription, leader: EvaluationRun | undefined, floor: EvaluationRun | undefined): MetricSample | null {
  if (!leader) return null;
  const runs = floor ? [leader,floor] : [leader];
  const values = runs.map(run => atPath(run.scores.overall,description.path));
  if (values.every(value => value === null)) return null;
  if (values.every(value => value === values[0])) {
    return {kind:'single',leader:pipelineName(leader),rows:[{name:'Every pipeline',color:'var(--lab-accent)',text:catalog.format(description.path,values[0]),length:1,floor:false}]};
  }
  const ceiling = catalog.ceiling(description.path,values);
  return {kind:'bars',leader:pipelineName(leader),rows:runs.map((run,index) => ({name:rowName(run),color:runColor(run),
    text:catalog.format(description.path,values[index]),length:catalog.barLength(description.path,values[index],ceiling),floor:isFloor(run)}))};
}

/** The pipeline context recall ranks first is the top one, not the best at every metric: on the latency, the floor is faster. */
function rowName(run: EvaluationRun): string { return isFloor(run) ? 'Random floor' : 'Top pipeline'; }

function answerRole(catalog: MetricCatalog, path: string): AnswerRole {
  if (KEY_FACT_METRICS.includes(path)) return 'right';
  return catalog.lowerIsBetter(path) ? 'serving' : 'sources';
}

/** The answers from each context, the most correct first, told apart by their context alone. */
function sampleOfAnswers(catalog: MetricCatalog, path: string, answers: AnswerRun[]): MetricSample | null {
  const scored = rankedAnswers(answers).flatMap(run => { const value = atPath(run.scores.overall,path); return value === null ? [] : [{run,value}]; });
  if (!scored.length) return null;
  const ceiling = catalog.ceiling(path,scored.map(item => item.value)), tied = scored.length > 1 && scored.every(item => item.value === scored[0].value);
  const rows = scored.map(({run,value},index) => ({name:variantName(run.layers['context'] ?? null),color:index === 0 ? 'var(--lab-accent)' : 'var(--muted)',
    text:catalog.format(path,value),length:catalog.barLength(path,value,ceiling),floor:false}));
  return {kind:tied ? 'single' : 'bars',leader:'',rows:tied ? rows.slice(0,1) : rows};
}
