import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { firstValueFrom } from 'rxjs';
import { Evaluations } from './evaluations';

describe('Evaluation datasets', () => {
  beforeEach(() => TestBed.configureTestingModule({providers:[provideHttpClient(),provideHttpClientTesting()]}));
  it('reads a split as written, one question per line, and asks the server once', async () => {
    const evaluations = TestBed.inject(Evaluations), http = TestBed.inject(HttpTestingController);
    const questions = firstValueFrom(evaluations.dataset('v2','dev'));
    const again = firstValueFrom(evaluations.dataset('v2','dev'));
    http.expectOne('/api/datasets/v2/dev').flush('{"id":"a","question":"Line one\\nline two"}\n\n{"id":"b","question":"B?"}\n');
    expect((await questions).map(question => [question.id,question.question])).toEqual([['a','Line one\nline two'],['b','B?']]);
    expect(await again).toEqual(await questions);
    http.verify();
  });
});

describe('Latest evaluations', () => {
  beforeEach(() => TestBed.configureTestingModule({providers:[provideHttpClient(),provideHttpClientTesting()]}));
  it('reads the newest one of the split, and asks the server once', async () => {
    const evaluations = TestBed.inject(Evaluations), http = TestBed.inject(HttpTestingController);
    const latest = firstValueFrom(evaluations.latestAnswers('v2','dev'));
    http.expectOne('/api/answer-evaluations/v2/dev').flush(['2026-10-16T09-00-00Z','2026-12-13T22-26-11Z']);
    http.expectOne('/api/answer-evaluations/v2/dev/2026-12-13T22-26-11Z').flush({runs:[]});
    expect(await latest).toEqual({runs:[]});
    expect(await firstValueFrom(evaluations.latestAnswers('v2','dev'))).toEqual({runs:[]});
    http.verify();
  });
  it('is null for a split that has none', async () => {
    const latest = firstValueFrom(TestBed.inject(Evaluations).latestExtractors('v2','dev'));
    TestBed.inject(HttpTestingController).expectOne('/api/extractor-evaluations/v2/dev').flush([]);
    expect(await latest).toBeNull();
  });
});
