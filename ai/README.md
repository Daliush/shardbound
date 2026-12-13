# Shardbound AI

The Python side of the project: the code that calls or evaluates models (design doc §3.1). It holds one step of the Arbiter's evaluation dataset, the wording and the split (`dataset/`), the Arbiter's RAG, built step by step (`rag/`), and the Arbiter itself, which answers from the RAG's context (`arbiter/`) and whose answers code and the baseline's key-fact extractor score (`arbiter/evaluation/`), the extractors measured against labels (`arbiter/evaluation/key_facts/`).

```bash
# from ai/
uv run pytest                                      # the tests; no model is called
uv run python -m dataset build v2 --base v1        # word and split a version (scripts/build-dataset.sh runs both steps)
uv run python -m rag index                         # write the chunks and their vectors into the database
uv run python -m rag evaluate --description "…"    # score every pipeline and context on the dev questions (or name some)
uv run python -m rag compare <recorded> <new>      # two evaluations run by run; --max-drop fails on a lower context recall
uv run python -m rag evaluate --baseline --description "…"   # the baseline only, as CI does (rag/baseline.py)
uv run python -m rag check-evaluation              # CI's "Evaluation is fresh": does this branch commit its evaluation?
uv run python -m arbiter ask "…"                   # answer one question: the baseline's context, then Claude Haiku 5.5
uv run python -m arbiter.evaluation --description "…"   # answer every dev question from each context, grade the answers
uv run python -m arbiter.evaluation.key_facts label     # write the key facts of the baseline's answers, to label
uv run python -m arbiter.evaluation.key_facts evaluate --description "…"   # score Luna 6 and Jev against the labels
```

## What `dataset/` does

Every question and every answer key comes from `engine/dataset` (Java): the scenarios, the factual and deck questions it computes, and the simple-rule and unanswerable questions it keeps, written once. This module only does what needs a model, and the split:

1. **Wording.** Each question is rewritten the way a player would ask it, then checked twice: by code (every card name, keyword and number kept, no card or rule number added), then by a second model call that compares it with the template (same situation, same question). A rewrite that fails keeps its template, and the manifest lists it with its reason. A rewrite can pass both checks and still be wrong: `kept-templates.json` in the version's folder maps such a question to the reason a review gave, and it keeps its template. A deck question is reworded without its decklist, which is appended afterwards, so the model never sees the deck.
2. **Split.** Each question has a group, and a group sits on one side only: an interaction, a card, a rule, a deck mutation, an invented name or an open point. About 10% of each category's groups go to dev, drawn with a fixed seed.
3. **Output.** The two final datasets, `dataset-dev.jsonl` (to tune the RAG) and `dataset-test.jsonl` (for the published numbers), and `manifest.json`. The version's `hand-check.jsonl`, the sample checked by hand, is refreshed from the new datasets, its reviews kept.

**Nothing is worded or drawn twice.** With `--base <previous version>`, a question whose template has not changed keeps the previous version's wording, and a group keeps its side: only new or changed questions go to the model, and only new groups are drawn. Scores then stay comparable between versions, since the same question reads the same. Each new version becomes the base of the next.

**The model never writes an answer.** It only rewords a question.

## The model

Luna 6 (`gpt-6-luna`), a family no evaluated configuration uses (design doc §3.3), called through an OpenAI-compatible chat-completions API:

| Variable | Value |
|---|---|
| `LUNA_BASE_URL` | `https://api.openai.com/v1`, the API root: the client adds `/chat/completions` |
| `LUNA_MODEL` | `gpt-6-luna` |
| `LUNA_API_KEY` | the key |
| `LUNA_REASONING_EFFORT` | optional, sent as `reasoning_effort`; v1 used `low` |
| `LUNA_TEMPERATURE` | optional; 1 by default, the only temperature `gpt-6-luna` takes |

The run prints the model and the settings it sends (never the key) before its first call, and the manifest records them. Every response is cached on disk by model, settings and prompt (`ai/.cache/llm/`, not committed): a rerun calls nothing. Since `gpt-6-luna` cannot run at temperature 0, reproducibility rests on the committed files and `--base`, not on the model.

`--fake` uses a fake model instead, for the tests and for a dry run without a key, into `preview`.

## One line of a final dataset

```json
{"id":"anchor+destroy/opponents/protected/root.root-sentinel/neutral.crystal-rupture","category":"interaction","group":"anchor+destroy","split":"test","question":"My opponent played Root Sentinel last turn. What happens to it if I cast Crystal Rupture on it?","template_question":"My opponent played Root Sentinel on their last turn. If I cast Crystal Rupture on it, what happens to it?","wording":"paraphrase","answerable":true,"source":"engine","key_facts":["Root Sentinel is anchored: it is not destroyed."],"citations":["11.3.2","11.3.3","11.3.1"],"rules":["11.3.2","11.3.3"],"context_rules":["11.3.1"],"cards":["neutral.crystal-rupture","root.root-sentinel"],"trace":["CardPlayed[6.3]","AnchorPrevented[11.3.2, 11.3.3]","SpellResolved[6.3, 3.5]"]}
```

- The Arbiter sees `question` only. The grading reads `key_facts`, `citations` (what a correct answer cites: the rules of a scenario or a deck question, the card of a factual question, the rule of a simple-rule question) and `answerable`. `category`, `group` and `split` serve the reports and the tuning.
- `wording`: `paraphrase`, `template` (the rewrite failed its check), or `written` (a simple-rule question Luna wrote for v1, kept as it was).

## Code

| Module | Role |
|---|---|
| `dataset/build.py` | Reads the engine's five files and the base version, words what is new, splits, writes the two datasets and the manifest |
| `dataset/wording.py`, `dataset/prompts.py` | The rewording and its two checks; the prompts, hashed into the manifest |
| `dataset/content.py` | The card names and keywords the code check protects |
| `dataset/split.py` | The split by group, kept from the base version |
| `dataset/llm.py` | The model behind one interface: the OpenAI-compatible client, the disk cache, the fake |

`tests/dataset/test_versions.py` checks every committed version (each file holds only its side, no group on both sides, counts match the manifest, abstentions exactly for unanswerable questions), so CI guards the data as well as the code.

## What `rag/` does

The Arbiter's RAG (design doc §5.2), one brick at a time, each measured on the dev questions before the next.

**The chunks** come from `engine/corpus` (Java), which writes `ai/.corpus/chunks.jsonl`: one per rule, vocabulary term and card, with their refs. The file is only a handoff: `python -m rag index` reads it into the database, and **the database is the RAG's only source of chunks**. Every retriever of an evaluation is built from the indexed chunks, so a run can never mix two versions of the corpus, even if the chunks were regenerated without indexing.

**The index** lives in Postgres with pgvector (the `db` service of `compose.yaml`): a `chunks` table, and a `chunk_embeddings` table with one vector per chunk and embedding model. `python -m rag index` embeds only the chunks whose text changed since a model last did, so a run where nothing changed loads no model.

The tables are created from the entities when missing, never altered: there are no migrations, since everything in them is rebuilt from the repository. After a change to an entity, drop the database (`docker compose down -v`, from the root) and build the index again: every chunk is embedded again, about a minute on CPU. A change of an embedding model's format needs nothing: the index keeps the vectors under the model's name and format (`qwen3-0.6b/float32`), so it embeds every chunk again by itself.

**The retrieval metrics** score a retriever, which ranks the chunk ids for a question, best first:

```text
retriever random, expand None, rerank None, context None, answer None on v2 dev, 61 answerable questions

| Questions | Count | Context recall | Recall@10 | Recall@20 | Binary nDCG@10 | Binary nDCG@20 | MRR | Candidates |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| all | 61 | 8.9% | 8.9% | 11.9% | 0.056 | 0.067 | 0.093 | 191.0 |
| ...
```

- **Context recall** decides: the share of a question's relevant chunks the prompt would hold. For a run that ends with a ranking, its first 10 (`PROMPT_SIZE`), so it is Recall@10; for a run that ends with a context, every chunk of it, read with its number of chunks.
- **Recall@k** is the share of a question's relevant chunks found among the first k: 10 is the ranked chunks every context keeps, 20 the prompt of the 20-chunk variant.
- **Binary nDCG@k** says how high the relevant chunks sit among the first k, from 0 to 1. Every relevant chunk gains 1 and any other chunk 0; a gain at rank r is worth 1 / log2(r + 1) (1 first, 0.5 third, 0.29 tenth); the sum is divided by that of the best ranking, every relevant chunk first. A question whose only relevant chunk is tenth keeps its whole Recall@10, but scores 0.29.
- **MRR** is the mean of 1 / the rank of the first relevant chunk: it says whether the good chunks come first.
- **The recall curve** (`mean_recall_curve`, in the evaluation's file, not the table) is Recall@k for every k from 1 to the longest list: it compares retrievers at the same number of chunks, such as the refs expansion's 41 candidates against the fusion's top 41. Each question also keeps the rank of each of its relevant chunks (`relevant_ranks`), from which every metric is read.
- **Candidates** is the mean number of chunks a run ranks. Without a reranker, the retriever's whole list: random, dense-qwen3-0.6b, rrf-bm25-dense, bm25l and bm25+ return all 191; the other BM25 variants return only the chunks sharing a word with the question; the expansion 41 on average. After a reranker, the candidates it reordered: 20, or the expansion's whole list. After a context, the chunks the prompt holds. The share of the relevant chunks among all of them is the last value of the recall curve: after the expansion, the most a reranker could keep.
- A question's relevant chunks are its `citations`. An unanswerable question has none and is left out. Every question weighs the same.
- The random retriever is the floor. With 61 questions, one question moves a score by about 1.6 points, and a category of 7 questions is noise: dev says which way to go, test (596 questions) gives the published numbers.

`rag/` has one package per responsibility; the command line (`rag/__main__.py`) only reads its arguments, calls a service and prints.

```
rag/
├── __main__.py                 the command line: index, evaluate, compare; it calls a service and prints
├── chunks.py                   the chunks engine/corpus writes
├── named_cards.py              NamedCardFinder: the cards a question names, for the expander and the contexts
├── pipeline.py                 Pipeline, build_pipeline: the techniques a run's layers name, the context last, for
│                               the Arbiter; build_ranking_techniques, the ones before the context
├── comparison/                 two saved evaluations, run by run: comparison_service.py, comparison_table.py
├── gate/                       what CI asks of a pull request: retrieval_inputs.py (the files an evaluation depends
│                               on), git_history.py, fresh_evaluation.py (a change commits its evaluation)
├── indexing/
│   └── indexing_service.py     the index: the chunks into the database, then each model's vectors of the changed ones
├── repository/                 the database, Postgres with pgvector, through SQLAlchemy
│   ├── database.py             the connection; the tables created from the entities
│   ├── entities.py             ChunkRow, ChunkEmbeddingRow
│   ├── chunk_repository.py     ChunkRepository, ChunkRepositoryPostgres
│   ├── embedding_repository.py EmbeddingRepository, EmbeddingRepositoryPostgres: the vectors, ranked by cosine
│   └── evaluation_repository.py EvaluationRepository, EvaluationRepositoryFile: one file per evaluation
├── retrievers/
│   ├── __init__.py             Retriever: rank_chunks(question) → chunk ids, best first; CANDIDATE_COUNT
│   ├── registry.py             every retriever by name
│   ├── random/                 the floor
│   ├── bm25/                   bm25_retriever.py, bm25_variants.py (the list of BM25 variants)
│   ├── dense/                  embedding_models.py (the list of models), chunk_embedding.py (a chunk and its vector),
│   │                           chunk_embedder.py (embed the changed chunks), dense_retriever.py (rank by cosine)
│   └── fusion/                 rrf_retriever.py (several rankings merged by rank)
├── expanders/
│   ├── __init__.py             Expander: expand_chunks(question, chunk ids) → them and the chunks it adds
│   ├── registry.py             every expander by name
│   └── refs/                   refs_expander.py (the named cards and the refs)
├── contexts/
│   ├── __init__.py             ContextBuilder: build_context(question, ranked ids) → the chunks the prompt holds;
│   │                           PROMPT_SIZE
│   ├── registry.py             every context by name
│   └── named_cards/            named_cards_context.py (the first 10, the named cards, with or without their refs)
├── technique.py                Step (retriever, expand, rerank, context) and Technique, what the four have in common;
│                               hand_on, what the next step reads (a retriever's top 20)
├── baseline.py                 BASELINE, the pipeline the Arbiter answers with and CI checks against main
├── device.py                   where the models run: read_device() (RAG_DEVICE, "cpu" by default);
│                               describe_device(), what an evaluation records
├── rerankers/
│   ├── __init__.py             Reranker: rerank_chunks(question, candidate ids) → every candidate, reordered
│   ├── registry.py             every reranker by name
│   ├── cross_encoder_reranker.py  CrossEncoderReranker: what both rerankers share (rank, load in float32)
│   ├── minilm/                 minilm_reranker.py (MiniLM-L6, a small cross-encoder)
│   └── qwen3/                  qwen3_reranker.py (Qwen3-Reranker-0.6B, a cross-encoder built on an LLM)
└── evaluation/
    ├── evaluation_service.py   the flow: evaluate_all builds the techniques, evaluate_combinations each retriever's
    │                           node, continue_with the tree under it, apply a node, score its run
    ├── stages.py               Stage, a node of the tree: a technique, its parent, what it handed on per question
    ├── questions.py            Question: every question of a split, its relevant chunks, answerable or not
    ├── metric_description.py   MetricDescription: where a value is, its name, how it is written (Display), what it
    │                           does, how, and what it represents
    ├── retrieval_metrics.py    RetrievalMetric: score(relevant ranks) → one question's value; RecallAtK(k),
    │                           BinaryNdcgAtK(k), ReciprocalRank(), ContextRecall(prompt size), the decision metric;
    │                           RANKING_METRICS and CONTEXT_METRICS, what scores a ranking and a context
    │                           (find_step_metrics); CUTOFFS
    ├── scores.py               QuestionResult, Scores, Report; score_question, score_group (a run or a category);
    │                           GROUP_VALUE_DESCRIPTIONS; list_metric_descriptions() (every value described)
    ├── runs.py                 Evaluation, Run and its Layers: {"retriever": "bm25", "expand": null, "rerank": null, …}
    ├── evaluation_json.py      an evaluation as the JSON the benchmark explorer reads, and its name
    ├── code_commit.py          the commit evaluated, "-dirty" with uncommitted changes
    └── report_table.py         the Markdown table
```

- A retriever extends `Retriever`. Adding a BM25 variant is one line of `bm25_variants.py`, a dense model one line of `embedding_models.py`; the registry names them `bm25-…` and `dense-<model>`. A fusion is one registry entry naming the retrievers it fuses, built as they are alone: `rrf-bm25-dense`.
- **The pipeline is four steps** (`technique.py`): retriever, expand, rerank, context. Each technique extends `Technique`, through `Retriever`, `Expander`, `Reranker` or `ContextBuilder`, and gets its name from its registry: an expander (`refs`, `RefsExpander`) adds to what it is handed the cards the question names and the refs of all of them; a reranker (`minilm-l6`, `MiniLMReranker`, or `qwen3-reranker-0.6b`, `Qwen3Reranker`, each loading its own model through `CrossEncoderReranker`) returns every candidate it is handed, reordered, the context keeping the first 10. A retriever hands the next step its first 20 chunks (`CANDIDATE_COUNT`), every other step its whole list (`hand_on`). The cards a question names are found by `NamedCardFinder` (`named_cards.py`), which both the expander and the contexts use.
- **The context is what the RAG hands the Arbiter**, the last step (`contexts/`): a `ContextBuilder` chooses, in the ranking it is handed, the chunks the prompt holds, and nothing cuts them again. Both contexts are one class, `NamedCardsContext`, with one setting. `top10-plus-named-cards` keeps the first 10 chunks of the ranking (`PROMPT_SIZE`), then the cards the question names that the reranker ranked past them. `top10-plus-named-cards-refs`, the baseline's since the dev answers chose it, then adds the chunks these cards refer to, one level deep, card by card in the question's order: the reranker ranks the rules a card relies on low, and the cut drops them. `Pipeline` (`pipeline.py`) runs the techniques a run's layers name, the baseline's for the Arbiter, the context last; `build_pipeline` refuses layers that name no context.
- **Context recall (`ContextRecall`) decides, on every run** (`find_step_metrics`): a run that ends with a ranking gets it on its first `PROMPT_SIZE` chunks, Recall@10, then every metric of its order (`RANKING_METRICS`); a run that ends with a context gets it on every chunk of it, then Recall@10 and nDCG@10, the ranking's it cuts when that ranking holds 10 chunks or more (`CONTEXT_METRICS`). A context has no metric of an order past them and no recall curve, keeps every chunk of it in `top_chunk_ids` where a ranking keeps 20, and its `Candidates` is the number of chunks the prompt holds. Which context the Arbiter serves is chosen on the dev answers, never on the test split's.
- **`evaluate` builds the tree of every pipeline** (`stages.py`): each retriever is a node, and under each node, each technique of the next step makes a child, the step skipped makes none. A `Stage` holds its technique, its parent and what it handed on for each question, so going up the parents gives the run's name and what each step did. Every node is computed once and is a run: 6 per retriever with `refs`, `minilm-l6` and `qwen3-reranker-0.6b`, and each of these again with each of the two contexts, 18 in all, so the benchmark explorer can build any pipeline. A run's list is what its last step handed on: the retriever's whole ranking, the ~41 candidates of the expansion, the 20 or ~41 a reranker reordered, or the chunks of a context. Each question also keeps how long its pipeline took (`seconds`), and each score block the latency's p50 and p95.
- **A retrieval metric extends `RetrievalMetric`** and is one entry of `RANKING_METRICS`, which scores a ranking (`RETRIEVAL_METRICS`, `list_retrieval_metrics()`, the metrics of its order, after context recall), or of `CONTEXT_METRICS`, which scores a context, or of both: `score_question` gives each question its value, `score_group` averages it, and the report table and the evaluation file show it, with no other change. Its key `name.k` is written `{"name": {"k": …}}`, with `mean_` in a group's scores. The values of a group that are not a metric's mean, the number of questions and of candidates, the recall curve and the latency, are computed by `score_group` itself, and described in `GROUP_VALUE_DESCRIPTIONS` beside it. A test fails when a value of the scores has no description.
- The database is the RAG's, not only dense retrieval's: `chunks` (a chunk, its name and its refs, which the refs expansion reads) and `chunk_embeddings` (one vector per chunk and model). Each table has a repository contract and its Postgres implementation; the tests use in-memory ones.
- **Each `evaluate` is one evaluation**, a list of runs; each run is named by its layers: `{"retriever": "bm25", "expand": "refs", "rerank": null, "context": null, "answer": null}`, one technique per step, null for a step it skipped; `answer` is null: only the answers' evaluation names a generator. The evaluation is saved as a new file, `evals/reports/<version>/<split>/<timestamp>.json` (UTC, e.g. `v1/dev/2026-10-15T10-42-07Z.json`), never overwritten: the dataset, the time, the code commit (`-dirty` when a tracked file outside `evals/reports/` had uncommitted changes), the device the models ran on (`"cpu"` or the GPU's name, then torch's build, since the latency depends on it), its description (why it was run: `--description` is required and cannot be blank), the description of every value it scores (`metrics`: its path in a group's scores, its name, how it is written (`display`), what it does, how, and what it represents, as the code that computes it writes it), then per run its description (what each of its techniques does, which each writes from its settings), its scores, and for a run that ends with a ranking its recall curve, overall and by category, and each question's first 20 chunks, or every chunk of a context, the rank of each of its relevant chunks and its metrics, so the benchmark explorer can switch between runs and compare questions. There is no index: the game server lists a split's timestamps and serves each document as written (`GET /api/evaluations/{version}/{split}` and `…/{timestamp}`).
- `EvaluationRepository` saves an evaluation; `EvaluationRepositoryFile` writes it in the repository. A bucket will be one more implementation: `evaluation_json.py` gives the document and its name, a repository only stores them.

## What `arbiter/` does

The Arbiter answers a rules question (design doc §5.2): `arbiter.py` asks the RAG's pipeline for the context, then a generator writes the answer from it.

```bash
# from ai/, with the index built, the database running and Claude's key in CLAUDE_KEY
uv run python -m arbiter ask "I have Ash Warden on my board, and my opponent has no unit. What happens if I cast Roaring Pyre and then cast Tempest?"
```

It prints the context it read, the answer, its citations, whether it found one, any reply that was no answer, the tokens and the time.

| Module | Role |
|---|---|
| `arbiter/__main__.py` | The command line: `ask`, with the baseline's pipeline and generator |
| `arbiter/arbiter.py` | `Arbiter`: the pipeline's context, as `ContextChunk`s, then the generator's answer; `build_arbiter` builds it on the indexed chunks, which `read_indexed_chunks` reads for the evaluation too |
| `arbiter/reply_text.py` | The reply as `ask` prints it |
| `arbiter/generation/prompt.py` | The prompt, the same for every question: the instructions, the context's cards then its rules and terms, each in a tag that carries its id, then the question |
| `arbiter/generation/answer.py` | `Answer`, `{answer, citations, answerable}`, and its JSON schema |
| `arbiter/generation/__init__.py` | `Generator`: one model and its settings; `generate_answer` validates the reply and tries once more when it is no answer (`MAX_ATTEMPTS`), counting each failure |
| `arbiter/generation/completion.py` | `Completion`: the model's text, why it stopped, its tokens (`Usage`) and how long the call took; `Price`, a model's dollars per million tokens |
| `arbiter/generation/claude/` | `ClaudeGenerator`: Anthropic's API with structured outputs; the key is read from `CLAUDE_KEY`. Claude takes no temperature: each question gets one sample, which the cache keeps |
| `arbiter/generation/completion_cache.py` | Every completion kept in `ai/.cache/arbiter/`, by the generator's settings, the prompt and the attempt, with the time its call took: a rerun costs nothing. A completion cached before step 9 has no time and cannot be read: clear such a cache once |
| `arbiter/generation/registry.py` | Every generator by name; `BASELINE_GENERATOR` is `claude-haiku-5.5`, at medium effort and its list price |

`tests/arbiter/test_imports.py` checks three rules: `generation/` reads no RAG type, the RAG reads nothing of the Arbiter, and nothing but `arbiter/evaluation/` imports the evaluation. The tests call no model: `ScriptedGenerator` replies in their place.

## What `arbiter/evaluation/` does

It asks the Arbiter every question of a split, from each context of the baseline's ranking, then scores each answer against its key (design doc §6.3): one run per context and generator, so that two contexts are compared on the answers they give. Six metrics are code alone. Three more grade the outcome: whether an answer states its key facts needs a model, the baseline's extractor, Luna 6 (below), which reads each key fact in each answer, so the command also needs `LUNA_BASE_URL` and `LUNA_API_KEY` for a fact not yet read. Every reading is cached in `ai/.cache/key-facts/`.

```bash
# from ai/, with what `arbiter ask` needs, and LUNA_BASE_URL and LUNA_API_KEY for a key fact not yet read
uv run python -m arbiter.evaluation --description "Step 9: the first checks of the answers"
uv run python -m arbiter.evaluation --contexts top10-plus-named-cards --description "…"   # one context only
```

| Metric | Questions it scores | Value |
|---|---|---|
| Valid answers | all | 1 when one of the two tries is an answer in the schema's format |
| Answered | those with an answer to give | 1 when the answer does not refuse (`answerable` true); 0 when it refuses or with no answer |
| Correct refusals | those with no answer to give | 1 when the answer refuses; 0 when it answers or with no answer |
| Citation recall | those with an answer to give | the share of the key's `citations` the answer cites; 0 with no answer |
| Citation precision | those with an answer to give, whose answer cites a right or a wrong id | the right ids (in the key) over the right and the wrong ones; a rule another event of the trace carries and a card the question names are tolerated, counted neither way |
| Step order | scenarios whose answer cites rules of two steps or more | the share of pairs of cited rules from two steps cited in the order of the steps |
| Key facts stated | those with an answer to give | the share of the question's key facts the extractor reads as stated; 0 with no answer. Averaged per question, so a missing or contradicted fact costs one fact out of its question's |
| Correct answers | those with an answer to give | 1 when every key fact is stated; 0 when one is missing or contradicted, or with no answer |
| No contradiction | those with an answer to give | 1 when the answer contradicts no key fact; 0 when it contradicts one, or with no answer. A complement, like answered, so that every share reads higher is better |

A step is the rules one key event carries. The answer key lists each rule once, so a rule two key events carry, like 9.3 for two Death abilities, counts at its first step.

The extractor reads a refusal like any answer, since the player gets its text. What an answer adds is not graded unless it contradicts a key fact. On v2 dev, every multi-step answer leaves out that the spell goes to the graveyard, so none is a correct answer: weighing facts by importance waits for a v3 dataset (`docs/decisions/rag.md`, step 11).

| Module | Role |
|---|---|
| `arbiter/evaluation/__main__.py` | The command line, its own since nothing of the Arbiter imports its evaluation |
| `arbiter/evaluation/evaluation_service.py` | The flow: `evaluate_answers` builds the baseline's ranking techniques and extractor once, then for each context and generator `evaluate_run` asks every question, `read_key_facts` has the extractor read each key fact in the answer, and each reply is scored |
| `arbiter/evaluation/answer_keys.py` | `AnswerKey`: a dataset line, as the metrics read it |
| `arbiter/evaluation/trace_steps.py` | A scenario's trace read: the rules each event carries, and `find_steps`, the key events' rules grouped by step |
| `arbiter/evaluation/answer_metrics.py` | `QuestionMetric`, a metric's key and description; `AnswerMetric` and the six metrics code computes from the answer alone, each describing itself; `ANSWER_METRICS` |
| `arbiter/evaluation/key_fact_metrics.py` | `KeyFactMetric` and the three metrics computed from the extractor's verdicts; `KEY_FACT_METRICS` |
| `arbiter/evaluation/runs.py` | `AnswerRun`, with the `GradingExtractor` that read its key facts, and `AnswerEvaluation` |
| `arbiter/evaluation/answer_scores.py` | `score_answer`, a question's result with each key fact's reading (`KeyFactResult`); `score_group`, a group's means, how many questions each metric scored, tokens, cost and latency; every value of a group described; `QUESTION_METRICS`, both families in report order |
| `arbiter/evaluation/evaluation_json.py`, `answer_evaluation_repository.py` | The file, shaped like a retrieval evaluation, saved as `evals/answers/<version>/<split>/<timestamp>.json`; read back for `key_facts label` (`find_newest_evaluation_name`, `read_evaluation`, `find_recorded_answers`) |
| `arbiter/evaluation/report_table.py` | What the command prints |

The file records where the RAG's models ran (`device`), and each run is named by its layers, the RAG's techniques, its context among them, then the generator under `answer`, with the generator's settings and price, and the extractor that read its key facts, with its settings and price. Each question keeps its context's ids, its answer (null when no try gave one), its failed tries, each key fact with the extractor's verdict, how sure it was when it says, the model that read it, its tokens, cost and time (null with no answer), each metric's value (null when it does not apply), its tokens, its cost and its time. A group's cost is the Arbiter's: the readings only grade the answer. The time is the model call's, which the cache keeps, so a rerun reports the first call's latency.

## What `arbiter/evaluation/key_facts/` does

Each answerable question has key facts, written by the engine: "Ash Warden is destroyed.", "Your opponent takes 2 damage.". An answer is free text, so code cannot tell whether it states them. An **extractor** reads one fact in one answer and gives one of three verdicts: the answer `states` it, `contradicts` it, or it is `not_mentioned` (design doc §6.3). The baseline's grades the answers' evaluation (above); its own errors are measured against reference verdicts, the labels.

| Extractor | Model | How it is asked | Key |
|---|---|---|---|
| `luna-6`, the baseline | `gpt-6-luna`, reasoning effort low, through an OpenAI-compatible API; the registry sets both, so `LUNA_MODEL` and `LUNA_REASONING_EFFORT`, the dataset's, are not read | A system prompt, then the question, the answer and the fact in tags; structured outputs hold the reply to `{"verdict": …}` | `LUNA_BASE_URL`, `LUNA_API_KEY` |
| `jev` | `jev-latest`, TypeSafe's decision model | One typed question, a `choice` between the three verdicts: the question and the answer as its `state`, the fact in its `instructions`. Jev also gives how sure it is | `JEV_KEY` |

Both are told the same meaning for each verdict (`VERDICT_MEANINGS`) and the same reading rule: judge only what the answer says, the question only tells who "you" is. Both come from families the Arbiter does not answer with. Jev's API names no fixed version, so each reading keeps the version that answered (`jev-1.14.0` in December 2026).

```bash
# from ai/: the file to label, from the baseline's run in the newest answers' evaluation of v2 dev
uv run python -m arbiter.evaluation.key_facts label
uv run python -m arbiter.evaluation.key_facts label --answers v2/dev/2026-11-13T14-09-51Z.json --version v2 --split dev
# then, once every fact has a verdict and the labels are committed
uv run python -m arbiter.evaluation.key_facts evaluate --description "Step 10: Luna 6 and Jev against the labels"
uv run python -m arbiter.evaluation.key_facts evaluate jev --description "…"   # one extractor only
```

1. **`label`** writes `evals/labels/<version>/<split>/key-facts.json`: each answer the baseline recorded, with its question and its key facts, each with `"verdict": null`. The file holds what each verdict means, as the extractors are told it. It never writes over a labels file that exists, and refuses an answers' evaluation of another split or recorded `-dirty`.
2. **Each `verdict` is filled in**: `states`, `contradicts` or `not_mentioned`, never with an extractor's verdict and without opening the extractors' cached readings: the labels are what the extractors are measured against. On v2 dev, three Claude Opus agents labeled every fact alone, and a fourth reading settled the 11 facts they split on (`docs/decisions/rag.md`, step 10), so the extractors' numbers are their agreement with Claude Opus. Then commit them; they are frozen, and a later correction is a commit of its own, with its reason.
3. **`evaluate`** refuses labels with a verdict missing, uncommitted, or given under other meanings than the extractors are told: a run on part of them would show the extractors' verdicts on facts still to label. It asks each extractor for its verdict on every fact and scores it against the label, then saves `evals/extractors/<version>/<split>/<timestamp>.json`. Every reading is kept in `ai/.cache/key-facts/`, by the extractor's settings and the question, the answer and the fact: a rerun costs nothing. The extractor is chosen on dev: its dev error rate is a selection number, and the test split only publishes the chosen extractor's.

| Metric | Facts it scores | Value |
|---|---|---|
| Agreement | all | 1 when the extractor's verdict is the label's |
| Precision of "states" | those the extractor reads as stated | 1 when the label says stated: a wrong "states" makes a wrong answer look right |
| Recall of "states" | those labeled stated | 1 when the extractor reads them as stated: a missed one makes a right answer look wrong |

| Module | Role |
|---|---|
| `key_facts/__main__.py` | The command line: `label` and `evaluate` |
| `key_facts/fact_reading.py` | `FactInAnswer`, what an extractor reads; `FactReading`, its `Verdict`, how sure it is, the model that answered, the tokens and the time; `VERDICT_MEANINGS` and `READING_RULE`, the words every extractor is told |
| `key_facts/extractors/__init__.py` | `KeyFactExtractor`: `ask_model(fact)`, one call, and `read_fact(fact)`, through the cache |
| `key_facts/extractors/luna/`, `jev/` | One class each, calling its API through `json_api.py` (tried again while the API answers 429 or 5xx; the time is the answering request's) |
| `key_facts/extractors/reading_cache.py`, `registry.py` | The readings kept on disk; every extractor by name, `BASELINE_EXTRACTOR` is `luna-6` |
| `key_facts/fact_labels.py`, `fact_labels_json.py`, `fact_label_repository.py` | The labels, their file, where it is kept |
| `key_facts/labeling_service.py` | `write_labels_to_fill`: the file to label, from an answers' evaluation; `list_answers_to_label`, which `tests/arbiter/evaluation/key_facts/test_recorded_labels.py` reuses to check that every labels file still holds the dataset's facts and the recorded answers |
| `key_facts/extractor_evaluation_service.py` | `evaluate_extractors`: `find_finished_labels`, then each extractor reads every labeled fact; `evaluate_run` scores one extractor |
| `key_facts/runs.py` | `ExtractorRun` and `ExtractorEvaluation` |
| `key_facts/extractor_metrics.py`, `extractor_scores.py` | The three metrics, each describing itself; a fact's result and a group's scores, tokens, cost and latency |
| `key_facts/extractor_evaluation_json.py`, `extractor_evaluation_repository.py`, `report_table.py` | The file, saved beside the answers' evaluations, and what the command prints |

The file records the labels it scored (the answers' evaluation and the run they come from), then one run per extractor: its description, settings, price, the models that answered with how many facts each read, its scores, overall and by category, and each fact with its label, the extractor's verdict, how sure it was, the model, each metric's value, the tokens, the cost and the time. `tests/arbiter/evaluation/test_recorded_answers.py` refuses a tracked file recorded `-dirty`.

The tests call no model: `ScriptedExtractor` gives verdicts in their place, and the two extractors' requests go to a fake HTTP transport.

## Running the RAG on a new machine

Needs **JDK 21** (the engine writes the chunks), **uv** (Python and its packages), and **Docker** (the database). No GPU: everything runs on the CPU, and a GPU only speeds up the models (below).

```bash
# from the repository root: chunks, database and vectors, in one go
scripts/build-index.sh
# then, from ai/
uv run python -m rag evaluate random bm25 dense-qwen3-0.6b --description "A first look"
# or both, from the root: the index, then the evaluation with these arguments
scripts/evaluate.sh random bm25 dense-qwen3-0.6b --description "A first look"
```

- `uv` installs the exact versions of `uv.lock`, with the **CPU build of torch** on every platform (`pyproject.toml` points uv at PyTorch's CPU index), about 200 MB instead of 2 GB.
- The first index run downloads each embedding model once from Hugging Face (Qwen3-Embedding-0.6B: about 1.2 GB) into its cache. On Windows, a warning about symlinks only means the cache copies files instead of linking them. The first evaluation with a reranker downloads its model too: Qwen3-Reranker-0.6B is about 1.2 GB.
- On the CPU, Qwen3-Reranker takes about 50 s a question, so an evaluation that runs it after every retriever takes hours: name the rerankers (`--rerankers minilm-l6`) to leave it out, or run them on a GPU (below).
- The database is local: `docker compose up -d --wait db`, user and password `shardbound`, port 5432. `RAG_DATABASE_URL` points elsewhere, as a SQLAlchemy URL (`postgresql+psycopg://user:password@host:port/database`).
- The tests need none of this: they use a fake model and an in-memory store, and call no model.

## Running the models on a GPU

The models, the embedding model and the rerankers, run on the CPU unless `RAG_DEVICE` names a GPU. On an AMD Radeon RX 6800 XT, the main pipeline (rrf + refs, v2 dev) takes 0.11 s a question with MiniLM-L6 and 1.15 s with Qwen3-Reranker (p50, evaluation of 2026-10-25), against 0.72 s with MiniLM-L6 on the CPU (2026-10-22). A one-off timing of Qwen3-Reranker alone, in float32 on the CPU, gave about 50 s a question.

`uv.lock` installs the CPU build of torch in `.venv`. The GPU build lives in a second environment, `.venv-gpu`: the locked packages, then the GPU build of torch over them. `UV_PROJECT_ENVIRONMENT` points `uv run` at it, and `UV_NO_SYNC=1` stops `uv run` from putting the CPU build back. `.venv` stays as the lock says, for the tests and the agents' hooks. The tested setup is the RX 6800 XT (target `gfx1030`) on Windows, with AMD's ROCm build of torch:

```bash
# from ai/, once: the second environment, then AMD's torch for gfx1030 in it (about 1.1 GB)
UV_PROJECT_ENVIRONMENT=.venv-gpu uv sync
VIRTUAL_ENV=.venv-gpu uv pip install --index-url https://stable.repo.amd.com/rocm/whl-next/ "torch[device-gfx1030]==2.14.0"
# every run on the GPU, from ai/
UV_PROJECT_ENVIRONMENT=.venv-gpu UV_NO_SYNC=1 RAG_DEVICE=cuda HIP_VISIBLE_DEVICES=1 uv run python -m rag evaluate --description "Why it is run"
# or from the root, the index first
UV_PROJECT_ENVIRONMENT=.venv-gpu UV_NO_SYNC=1 RAG_DEVICE=cuda HIP_VISIBLE_DEVICES=1 scripts/evaluate.sh --description "Why it is run"
```

- An AMD GPU is `cuda` too: the ROCm build of torch keeps CUDA's name. Another AMD card needs its own target in place of `gfx1030` ([AMD's list](https://github.com/ROCm/TheRock/blob/main/SUPPORTED_GPUS.md)); an NVIDIA card needs PyTorch's CUDA build instead (not tested here).
- `HIP_VISIBLE_DEVICES=1` hides the processor's integrated GPU, which ROCm counts first and which the `gfx1030` build cannot run on (`invalid kernel file`). `torch.cuda.get_device_name(i)` gives each device's name.
- After a change to `uv.lock`, run the two commands again: `uv sync` puts the CPU build back in `.venv-gpu` too.
- AMD's build is torch 2.14.0, below the 2.14.1 that `pyproject.toml` asks for: `UV_NO_SYNC=1` also keeps uv from checking it.
- Every model loads in float32, the format in which the CPU and the GPU gave the same rankings (reranker scores within 0.0001 on 6 dev questions, cosines within 0.000001 on 5 questions and 32 chunks). In bfloat16, the format the Qwen3 models' weights are stored in, the batch size alone moves Qwen3-Reranker's scores by about 0.07, and two builds of torch gave cosines up to 0.006 apart: enough to swap two close chunks. On the CPU of AMD's build, float32 is slow (2.7 s to embed a question): run the embedding model on the GPU there.
- Each evaluation records where its models ran (`device`: "cpu" or the GPU's name, then torch's build), since the latency depends on it and the commit alone does not say which torch ran.
