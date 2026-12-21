import { Component, ElementRef, OnDestroy, afterRenderEffect, computed, effect, inject, signal, untracked, viewChild } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { AnswerEvaluation, DatasetQuestion, Evaluation, EvaluationRun, ExtractorEvaluation } from '../api/evaluation';
import { Icon } from '../core/icon';
import { KEY_FACT_METRICS, answerScores, answeredPair, answersFrom } from './answer-model';
import { Categories } from './categories';
import { CategoryCurves } from './category-curves';
import { Evaluations } from './evaluations';
import { GraderPage } from './grader-page';
import { HeadToHead } from './head-to-head';
import { LabHistory } from './history';
import { decodeRun, isFloor, runKey } from './layer-model';
import { DECISION_METRIC, atPath, candidateSummary, differences, generic, humanize, metrics } from './metrics';
import { MetricCatalog } from './metric-catalog';
import { QuestionDetail } from './question-detail';
import { MetricsGraph } from './metrics-graph';
import { MetricGuide } from './metric-guide';
import { ComingSoon } from './coming-soon';
import { LabMotion } from './lab-motion';
import { Leaderboard } from './leaderboard';
import { PipelineBuilder } from './pipeline-builder';
import { ScoreComparison } from './score-comparison';
import { SPRING_PROPERTIES, placeMarker } from './springs';
import { Settings } from '../core/settings';
import { deviceName, pipelineName, pipelineKind, rankedRuns, runColor, variantName } from './presentation';
import { RecallChart } from './recall-chart';
import { FilmInvite } from './film/film-invite';
import { filmExample } from './film/film-model';
import { PipelineFilm } from './film/pipeline-film';
import { StepChain } from './step-chain';
import { DATASET_VERSIONS, LAB_TABS, LabState, readState, writeState } from './url-state';

@Component({
  selector:'app-lab-page',
  imports:[Icon,Categories,CategoryCurves,HeadToHead,QuestionDetail,LabHistory,Leaderboard,MetricsGraph,MetricGuide,PipelineBuilder,ComingSoon,LabMotion,RecallChart,ScoreComparison,GraderPage,FilmInvite,PipelineFilm,StepChain],
  host:{'[style]':'springs'},
  templateUrl:'./lab-page.html',styleUrls:['./lab-sky.css','./lab-page.css','./lab-nav.css','./lab-compare.css','./lab-evidence.css','./lab-page-mobile.css','./lab-exploration.css'],
})
export class LabPage implements OnDestroy {
  private readonly route = inject(ActivatedRoute); private readonly router = inject(Router); private readonly evaluations = inject(Evaluations);
  private readonly query = toSignal(this.route.queryParams,{initialValue:this.route.snapshot.queryParams});
  protected readonly state = computed(() => readState(this.query()));
  protected readonly report = signal<Evaluation | null>(null);
  /** The split's questions by id, for their wording and answer key; empty until loaded, or when the dataset can't be read. */
  protected readonly dataset = signal<ReadonlyMap<string,DatasetQuestion>>(new Map());
  /** The split's newest evaluations of the answers and of the models that could grade them, null when never recorded. */
  protected readonly answerReport = signal<AnswerEvaluation | null>(null);
  protected readonly extractorReport = signal<ExtractorEvaluation | null>(null);
  protected readonly splitTimes = signal<Record<string,string[]>>({dev:[],test:[]});
  protected readonly loading = signal(true); protected readonly error = signal(''); protected readonly copied = signal(false);
  protected readonly versions = DATASET_VERSIONS; protected readonly tabs = LAB_TABS;
  protected readonly key = runKey; protected readonly name = pipelineName; protected readonly humanize = humanize; protected readonly generic = generic;
  protected readonly deviceName = deviceName;
  protected readonly kind = pipelineKind;
  protected readonly copyMessage = signal('');
  /** The film that explains a pipeline: a first visit offers it, then it waits for "How it works". */
  protected readonly filmOpen = signal(false);
  /** Whether the offer of the film shows: on each visit until the film is seen or declined. */
  protected readonly filmOffered = signal(!filmSeen());
  /** Whether the evaluation has what the film tells: without it, neither the film, its offer nor its button shows. */
  protected readonly filmReady = computed(() => filmExample(this.runs(),this.dataset()) !== null);
  protected openFilm(): void { this.filmOffered.set(false); this.filmOpen.set(true); }
  protected declineFilm(): void { markFilmSeen(); this.filmOffered.set(false); }
  protected closeFilm(): void { markFilmSeen(); this.filmOpen.set(false); }
  protected markFilmSeenNow(): void { markFilmSeen(); }
  protected readonly views = [{id:'leaderboard',label:'Leaderboard'},{id:'builder',label:'Build'},{id:'compare',label:'Compare'},{id:'explore',label:'Explore'}];
  /** The pages for a closer look, under Explore: what each score means first. */
  protected readonly explore = [{id:'guide',label:'Guide'},{id:'grader',label:'Grader'},{id:'metrics',label:'All metrics'},{id:'categories',label:'By category'},{id:'questions',label:'Questions'},{id:'history',label:'History'}];
  /** The lab's springs, for every transition of its views. */
  protected readonly springs = SPRING_PROPERTIES;
  protected readonly color = runColor;
  /** Every value of the loaded evaluation, as its file describes it. */
  protected readonly catalog = computed(() => MetricCatalog.fromEvaluation(this.report()));
  /** The answers written from some pipelines' contexts, and their scores, as their own file describes them. */
  protected readonly answers = computed(() => this.answerReport()?.runs ?? []);
  protected readonly answerCatalog = computed(() => MetricCatalog.fromEvaluation(this.answerReport()));
  protected readonly graderName = computed(() => this.answers()[0]?.extractor?.name ?? '');
  protected readonly rankingMetric = computed(() => this.catalog().isContext(this.state().metric) ? DECISION_METRIC : this.state().metric);
  protected readonly scoreMetrics = computed(() => this.metrics().filter(metric => !this.catalog().isContext(metric)));
  protected readonly runs = computed(() => this.report()?.runs ?? []);
  protected readonly selected = computed<EvaluationRun | undefined>(() => this.runs().find(run => runKey(run.layers) === this.state().run) ?? this.runs()[0]);
  protected readonly builderLayers = computed(() => decodeRun(this.state().run) ?? this.selected()?.layers ?? {});
  protected readonly metrics = computed(() => metrics(this.runs()));
  protected readonly contenders = computed(() => this.state().pins.flatMap(key => { const run = this.runs().find(run => runKey(run.layers) === key); return run ? [run] : []; }));
  protected readonly comparison = computed(() => {
    const chosen = this.contenders().slice(0,2);
    for (const row of this.ranked()) { if (chosen.length < 2 && !chosen.includes(row.run)) chosen.push(row.run); }
    return chosen;
  });
  /** The scores either compared pipeline has: a score neither recorded would only show two dashes. */
  protected readonly comparedMetrics = computed(() => this.metrics().filter(metric => this.comparison().some(run => atPath(run.scores.overall,metric) !== null)));
  protected readonly comparedSides = computed(() => this.comparison().map((run,index) => ({name:'Pipeline ' + 'AB'[index],short:'AB'[index],scores:run.scores.overall})));
  protected readonly comparedScale = computed(() => this.runs().map(run => run.scores.overall));
  /**
   * The scores of the answers written from each compared pipeline's context: what the key facts say, then the others.
   * `missing` names the pipelines whose answers were not recorded. Null when the split has no answers at all.
   */
  protected readonly comparedAnswers = computed(() => {
    if (!this.answers().length) return null;
    const answers = this.comparison().map(run => answersFrom(this.answers(),run.layers));
    const scores = answerScores(answers.flatMap(run => run ?? []),this.answerCatalog());
    return {sides:answers.map((run,index) => ({name:'Pipeline ' + 'AB'[index],short:'AB'[index],scores:run?.scores.overall ?? {}})),
      lead:scores.filter(metric => KEY_FACT_METRICS.includes(metric)),others:scores.filter(metric => !KEY_FACT_METRICS.includes(metric)),
      missing:answers.flatMap((run,index) => run ? [] : ['AB'[index]])};
  });
  /** The pair whose answers can be compared, offered when one compared has none. */
  protected readonly answeredPair = computed(() => answeredPair(this.answers(),this.runs()));
  protected readonly ranked = computed(() => rankedRuns(this.runs(),this.rankingMetric(),this.catalog()));
  protected readonly baseline = computed(() => this.runs().find(isFloor));
  protected readonly graphRuns = computed(() => [...this.runs()].sort((a,b) => Number(isFloor(a))-Number(isFloor(b))));
  protected readonly activeView = computed(() => this.state().tab === 'head-to-head' ? 'compare' : this.state().tab);
  /** The main tab the page belongs to: Explore holds the pages for a closer look. */
  protected readonly section = computed(() => this.explore.some(view => view.id === this.activeView()) ? 'explore' : this.activeView());
  protected readonly title = computed(() => ({leaderboard:'Which pipeline finds the rules best?',metrics:'Every score, one at a time',guide:'What each score means',grader:'Why ' + variantName(this.graderName() || 'luna-6') + ' grades the answers',compare:'Two pipelines, side by side',builder:'Build a pipeline',questions:'Every question, every source',categories:'Scores by kind of question',history:'Evaluations over time'}[this.activeView()] ?? 'Benchmark'));
  protected readonly subtitle = computed(() => ({leaderboard:this.ranked().length + ' pipelines, the same ' + this.count() + ' questions.',builder:'Pick a variant for each step. Every score is a recorded run.',grader:'A grader checks which key facts an answer states. Two models were tried.'}[this.activeView()] ?? ''));
  protected readonly categories = computed(() => [...new Set(this.runs().flatMap(run => run.questions.map(question => question.category)))].sort());
  protected readonly count = computed(() => Number(this.runs()[0]?.scores.overall['question_count'] ?? 0));
  protected readonly times = computed(() => this.splitTimes()[this.state().split] ?? []);
  protected readonly questions = computed(() => {
    const unique = [...new Map(this.runs().flatMap(run => run.questions).map(question => [question.question_id,question])).values()];
    const query = this.state().search.toLowerCase();
    const matching = unique.filter(question => (!this.state().category || question.category === this.state().category) && (!query || question.question_id.toLowerCase().includes(query) || this.dataset().get(question.question_id)?.question.toLowerCase().includes(query) || this.runs().some(run => run.questions.find(row => row.question_id === question.question_id)?.top_chunk_ids.some(chunk => chunk.toLowerCase().includes(query)))));
    if (this.state().sort === 'disagreement' && this.contenders().length >= 2) {
      const deltas = new Map(differences(this.contenders()[0],this.contenders()[1],this.state().metric).map(row => [row.id,Math.abs(row.delta)]));
      return matching.sort((a,b) => (deltas.get(b.question_id) ?? -1)-(deltas.get(a.question_id) ?? -1));
    }
    return matching.sort((a,b) => a.question_id.localeCompare(b.question_id));
  });
  protected readonly extraReportFields = computed(() => Object.entries(this.report() ?? {}).filter(([key]) => !['dataset','evaluated_at','code','device','runs','description','metrics'].includes(key)));
  protected readonly extraRunFields = computed(() => {
    const run = this.selected();
    if (!run) return [];
    const fields = Object.entries(run).filter(([key]) => !['layers','scores','questions','description'].includes(key));
    for (const [key,value] of Object.entries(run.scores)) if (!['overall','by_category'].includes(key)) fields.push(['scores.' + key,value]);
    for (const [key,value] of Object.entries(run.scores.overall)) if (key !== 'mean_recall_curve' && typeof value !== 'number' && (typeof value !== 'object' || value === null || Object.values(value).some(child => typeof child !== 'number'))) fields.push(['overall.' + key,value]);
    return fields;
  });
  private generation = 0;
  private readonly reportRequest = computed(() => JSON.stringify([this.state().version,this.state().split,this.state().timestamp]));
  private readonly settings = inject(Settings);
  private readonly nav = viewChild.required<ElementRef<HTMLElement>>('nav');
  private readonly indicator = viewChild.required<ElementRef<HTMLElement>>('indicator');
  constructor() {
    effect(() => { this.reportRequest(); untracked(() => void this.load(this.state(),this.query()['pins'] === undefined)); });
    afterRenderEffect(() => this.slideIndicator(this.section()));
    // A change of theme moves the sun across the sky (lab-sky.css).
    document.documentElement.setAttribute('data-theme-transition','');
  }
  ngOnDestroy(): void { this.generation++; document.documentElement.removeAttribute('data-theme-transition'); }
  protected async load(state = this.state(), defaultPins = false): Promise<void> {
    const generation = ++this.generation;
    this.loading.set(true); this.error.set('');
    try {
      const [dev,test] = await Promise.all(['dev','test'].map(split => firstValueFrom(this.evaluations.timestamps(state.version,split))));
      if (generation !== this.generation) return;
      this.splitTimes.set({dev,test});
      const split = state.split || (test.length ? 'test' : 'dev'), times = split === 'test' ? test : dev;
      if (!times.length) { this.report.set(null); this.loading.set(false); if (state.split !== split) void this.update({split},true); return; }
      const timestamp = state.timestamp && times.includes(state.timestamp) ? state.timestamp : times.at(-1)!;
      // The answers come with the report, since they choose the pair compared first; without them, the lab shows the retrieval alone.
      const [report,answers] = await Promise.all([firstValueFrom(this.evaluations.report(state.version,split,timestamp)),
        firstValueFrom(this.evaluations.latestAnswers(state.version,split)).catch(() => null)]);
      if (generation !== this.generation) return;
      this.report.set(report); this.answerReport.set(answers);
      void this.loadDataset(state.version,split,generation);
      void this.loadExtractors(state.version,split,generation);
      const ranked = [...report.runs].filter(run => !isFloor(run)).sort((a,b) => (atPath(b.scores.overall,DECISION_METRIC) ?? -1)-(atPath(a.scores.overall,DECISION_METRIC) ?? -1));
      const keys = report.runs.map(run => runKey(run.layers));
      const run = keys.includes(state.run) || (state.tab === 'builder' && decodeRun(state.run)) ? state.run : runKey((ranked[0] ?? report.runs[0])?.layers ?? {});
      const pins = defaultPins ? answeredPair(answers?.runs ?? [],report.runs) ?? ranked.slice(0,2).map(run => runKey(run.layers)) : state.pins.filter(key => keys.includes(key));
      const availableMetrics = metrics(report.runs), metric = availableMetrics.includes(state.metric) ? state.metric : availableMetrics[0] ?? DECISION_METRIC;
      const next = {...state,split,timestamp,run,pins,metric};
      if (JSON.stringify(writeState(next)) !== JSON.stringify(this.query())) void this.router.navigate([], {relativeTo:this.route,queryParams:writeState(next),replaceUrl:true});
    } catch { if (generation === this.generation) { this.report.set(null); this.error.set('This evaluation could not be loaded. Check the connection and try again.'); } }
    finally { if (generation === this.generation) this.loading.set(false); }
  }
  private async loadDataset(version: string, split: string, generation: number): Promise<void> {
    try {
      const questions = await firstValueFrom(this.evaluations.dataset(version,split));
      if (generation === this.generation) this.dataset.set(new Map(questions.map(question => [question.id,question])));
    } catch { if (generation === this.generation) this.dataset.set(new Map()); }
  }
  private async loadExtractors(version: string, split: string, generation: number): Promise<void> {
    const extractors = await firstValueFrom(this.evaluations.latestExtractors(version,split)).catch(() => null);
    if (generation === this.generation) this.extractorReport.set(extractors);
  }
  protected update(changes: Partial<LabState>, replaceUrl = false): Promise<boolean> {
    return this.router.navigate([], {relativeTo:this.route,queryParams:writeState({...this.state(),...changes}),replaceUrl});
  }
  protected selectRun(key: string): void { void this.update({run:key}); }
  protected pin(key: string): void {
    const pins = this.state().pins;
    if (pins.includes(key)) void this.update({pins:pins.filter(pin => pin !== key)});
    else if (pins.length < 4) void this.update({pins:[...pins,key]});
  }
  protected changeComparison(index: number, key: string): void {
    const keys = this.comparison().map(run => runKey(run.layers));
    if (keys[1-index] === key) { [keys[0],keys[1]] = [keys[1],keys[0]]; }
    else keys[index] = key;
    void this.update({pins:keys,question:''});
  }
  protected compareRun(key: string): void {
    const other = this.ranked().find(row => row.key !== key)?.key;
    void this.update({tab:'compare',pins:[key,...(other ? [other] : [])],question:''});
  }
  /** A pipeline drawn in Build, against the best other one whose answers were recorded when its own were, so that the answers compare too. */
  protected compareBuilt(key: string): void {
    const pair = this.answeredPair();
    if (pair?.includes(key)) void this.update({tab:'compare',pins:[key,...pair.filter(other => other !== key)],question:''});
    else this.compareRun(key);
  }
  protected buildRun(key: string): void { void this.update({tab:'builder',run:key}); }
  protected compareAnswered(): void { const pair = this.answeredPair(); if (pair) void this.update({tab:'compare',pins:pair,question:''}); }
  protected metricName(metric: string): string { return this.catalog().name(metric); }
  protected candidateSummary(scores: EvaluationRun['scores']['overall']): string { return candidateSummary(scores,this.catalog()); }
  /** The split's latest evaluation, which describes every value it holds. */
  protected openLatest(): void { void this.update({timestamp:this.times().at(-1) ?? ''}); }
  protected openQuestion(id: string): void { void this.update({question:id,tab:'questions'}); }
  protected value(event: Event): string { return (event.target as HTMLInputElement).value; }
  protected date(timestamp: string): string { return new Date(timestamp.replace(/T(\d{2})-(\d{2})-(\d{2})Z/,'T$1:$2:$3Z')).toLocaleString('en-GB',{dateStyle:'medium',timeStyle:'short'}); }
  /** The tab's marker glides under the page open. */
  private slideIndicator(view: string): void {
    const tab = this.nav().nativeElement.querySelector<HTMLElement>('[data-tab="' + view + '"]'), indicator = this.indicator().nativeElement;
    if (tab) placeMarker(indicator,{x:tab.offsetLeft,y:0,width:tab.offsetWidth},this.settings);
    else indicator.style.opacity = '0';
  }
  protected async share(): Promise<void> { try { await navigator.clipboard.writeText(location.href); this.copied.set(true); this.copyMessage.set('Link copied.'); } catch { this.copyMessage.set('Copy the URL from your browser to share this view.'); } }
}

const FILM_SEEN = 'shardbound.lab.film-seen';
/** Whether this browser already watched, closed or declined the film; a browser that keeps nothing counts as a first visit. */
function filmSeen(): boolean { try { return localStorage.getItem(FILM_SEEN) === '1'; } catch { return false; } }
function markFilmSeen(): void { try { localStorage.setItem(FILM_SEEN,'1'); } catch { /* kept nowhere: the film is offered again next visit */ } }
