export type JsonValue = string | number | boolean | null | JsonValue[] | { [key: string]: JsonValue };
export type Fields = { [key: string]: JsonValue };
export type Layers = Record<string, string | null>;
export interface EvaluationQuestion extends Fields {
  question_id: string;
  category: string;
  top_chunk_ids: string[];
  recall_at: { [key: string]: number };
  reciprocal_rank: number;
  /** Where each cited chunk landed in the run's whole list, null when the run never returned it. */
  relevant_ranks: Record<string, number | null>;
  candidate_count: number;
}
/** What every evaluated pipeline has, whether its ranking or its answers were scored. */
export interface ScoredRun {
  description?: string;
  layers: Layers;
  scores: { overall: Fields; by_category: Record<string, Fields>; [key: string]: unknown };
}
export interface EvaluationRun extends ScoredRun {
  questions: EvaluationQuestion[];
  [key: string]: unknown;
}
/** One line of a dataset split, as the dataset wrote it: the question, worded, and its answer key. */
export interface DatasetQuestion extends Fields {
  id: string;
  category: string;
  question: string;
  answerable: boolean;
  key_facts: string[];
  citations: string[];
  cards: string[];
}
/**
 * How a value is written: a share (72.7%), a score from 0 to 1 (0.663), a count (61, 41.3), a time (1.27 s, 780 ms), an
 * answer's cost in US dollars ($0.00047).
 */
export type MetricDisplay = 'share' | 'score' | 'count' | 'seconds' | 'dollars';
/** One value of the scores, as the code that computes it describes it (ai/rag/evaluation/metric_description.py). */
export interface MetricDescription {
  /** Where the value is in the scores of a group: `mean_recall_at.10`, `question_count`. */
  path: string;
  name: string;
  display: MetricDisplay;
  what: string;
  how: string;
  represents: string;
}
export interface Evaluation {
  description?: string;
  dataset: { version: string; split: string };
  evaluated_at: string;
  code: string;
  /** Where the models ran: "cpu" or the GPU's name, then torch's build; absent from the files written before, all on the CPU. */
  device?: string;
  /** Every value of the scores, described; absent from the files written before each value described itself. */
  metrics?: MetricDescription[];
  runs: EvaluationRun[];
  [key: string]: unknown;
}
/** The answers a model wrote from one pipeline's context, `layers.answer` its name, scored. */
export interface AnswerRun extends ScoredRun {
  /** The model that read the key facts in the answers; absent from the files written before the key facts. */
  extractor?: { name: string; description: string };
}
/** An evaluation of the answers (ai/arbiter/evaluation/evaluation_json.py), its scores described as a retrieval's are. */
export interface AnswerEvaluation {
  dataset: { version: string; split: string };
  evaluated_at: string;
  metrics?: MetricDescription[];
  runs: AnswerRun[];
}
/** What an answer does with a key fact. */
export type Verdict = 'states' | 'contradicts' | 'not_mentioned';
/** One extractor, scored on the labeled facts: `label` is the reference verdict, `verdict` its own. */
export interface ExtractorRun {
  extractor: string;
  description: string;
  scores: { overall: Fields; by_category: Record<string, Fields> };
  facts: { question_id: string; label: Verdict; verdict: Verdict }[];
}
/** The key-fact extractors against the labels (ai/arbiter/evaluation/key_facts). */
export interface ExtractorEvaluation {
  dataset: { version: string; split: string };
  evaluated_at: string;
  /** Whose answers the labeled facts are read in. */
  labels: { layers: Layers };
  metrics?: MetricDescription[];
  runs: ExtractorRun[];
}


