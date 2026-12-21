import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, map, of, shareReplay, switchMap } from 'rxjs';
import { AnswerEvaluation, DatasetQuestion, Evaluation, ExtractorEvaluation } from '../api/evaluation';
import { withContextRecall } from './metrics';
@Injectable({providedIn:'root'})
export class Evaluations {
  private readonly http = inject(HttpClient);
  private readonly lists = new Map<string,Observable<string[]>>();
  private readonly reports = new Map<string,Observable<Evaluation>>();
  private readonly datasets = new Map<string,Observable<DatasetQuestion[]>>();
  private readonly newest = new Map<string,Observable<unknown>>();
  timestamps(version: string, split: string): Observable<string[]> {
    const path = this.path(version,split);
    if (!this.lists.has(path)) this.lists.set(path,this.http.get<string[]>(path).pipe(shareReplay({bufferSize:1,refCount:false})));
    return this.lists.get(path)!;
  }
  /** An evaluation as written, given its context recall when it was recorded before it (`withContextRecall`). */
  report(version: string, split: string, timestamp: string): Observable<Evaluation> {
    const path = this.path(version,split) + '/' + encodeURIComponent(timestamp);
    if (!this.reports.has(path)) this.reports.set(path,this.http.get<Evaluation>(path).pipe(map(withContextRecall),shareReplay({bufferSize:1,refCount:false})));
    return this.reports.get(path)!;
  }
  /** The split's questions with their wording and answer key; the server sends the file as written, one JSON per line. */
  dataset(version: string, split: string): Observable<DatasetQuestion[]> {
    const path = '/api/datasets/' + encodeURIComponent(version) + '/' + encodeURIComponent(split);
    if (!this.datasets.has(path)) this.datasets.set(path,this.http.get(path,{responseType:'text'}).pipe(map(parseLines),shareReplay({bufferSize:1,refCount:false})));
    return this.datasets.get(path)!;
  }
  /** The split's newest evaluation of the answers, null when they were never evaluated. */
  latestAnswers(version: string, split: string): Observable<AnswerEvaluation | null> { return this.latest(this.path(version,split,'answer-evaluations')); }
  /** The split's newest evaluation of the key-fact extractors, null when they were never evaluated. */
  latestExtractors(version: string, split: string): Observable<ExtractorEvaluation | null> { return this.latest(this.path(version,split,'extractor-evaluations')); }
  private latest<T>(path: string): Observable<T | null> {
    if (!this.newest.has(path)) this.newest.set(path,this.http.get<string[]>(path).pipe(
      switchMap(timestamps => timestamps.length ? this.http.get<T>(path + '/' + encodeURIComponent(timestamps.at(-1)!)) : of(null)),
      shareReplay({bufferSize:1,refCount:false})));
    return this.newest.get(path) as Observable<T | null>;
  }
  private path(version: string, split: string, kind = 'evaluations'): string { return '/api/' + kind + '/' + encodeURIComponent(version) + '/' + encodeURIComponent(split); }
}
function parseLines(jsonl: string): DatasetQuestion[] { return jsonl.split('\n').filter(line => line.trim()).map(line => JSON.parse(line)); }


