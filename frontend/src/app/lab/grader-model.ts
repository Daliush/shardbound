import { ExtractorEvaluation, ExtractorRun } from '../api/evaluation';
import { atPath } from './metrics';
import { variantName } from './presentation';

/**
 * How a grader read a fact, against the reference: the same verdict, a fact seen that the answer never gave, which can
 * make a wrong answer pass as correct, or another mistake.
 */
export type Reading = 'right' | 'inflated' | 'other';
export interface Grader {
  id: string;
  name: string;
  /** Whether it is the one that grades the answers. */
  chosen: boolean;
  /** Every fact it read, the right ones first, then the mistakes. */
  readings: Reading[];
  counts: Record<Reading,number>;
  /** What reading every fact cost, in US dollars. */
  totalCost: number | null;
  run: ExtractorRun;
}

const ORDER: Reading[] = ['right','other','inflated'];

/** The graders compared, the one chosen first. */
export function buildGraders(evaluation: ExtractorEvaluation | null, chosen: string): Grader[] {
  const graders = (evaluation?.runs ?? []).map(run => {
    const readings = run.facts.map(readingOf).sort((a,b) => ORDER.indexOf(a)-ORDER.indexOf(b));
    const cost = atPath(run.scores.overall,'mean_cost_dollars');
    const count = (reading: Reading) => readings.filter(other => other === reading).length;
    return {id:run.extractor,name:variantName(run.extractor),chosen:run.extractor === chosen,readings,
      counts:{right:count('right'),inflated:count('inflated'),other:count('other')},totalCost:cost === null ? null : cost*readings.length,run};
  });
  return graders.sort((a,b) => Number(b.chosen)-Number(a.chosen));
}

function readingOf(fact: ExtractorRun['facts'][number]): Reading {
  if (fact.verdict === fact.label) return 'right';
  return fact.verdict === 'states' ? 'inflated' : 'other';
}
