---
name: shardbound-rag
description: How Shardbound's RAG Arbiter is built and how to work on it with the maintainer — the step-by-step way of working, the pipeline and where each step's code lives, the chunks (rules, vocabulary terms, cards, refs), the retrieval metrics (relevant chunks = citations, Recall@10 / Recall@20, binary nDCG@10 / @20, MRR, context recall, candidates, the recall curve, what each metric says about itself, the random floor, dev noise), the contracts and registries of the retrievers (BM25, dense retrieval with pgvector, RRF), the refs expansion and the rerankers, the contexts (ai/rag/contexts) and the Arbiter's answer (ai/arbiter: the prompt, the generators, Claude), the answer metrics (valid answers, answered, correct refusals, citation recall and precision, step order, and from the key facts the extractor reads, key facts stated, correct answers, no contradiction; python -m arbiter.evaluation), the key-fact extractors (Luna 6, Jev) and their labels (python -m arbiter.evaluation.key_facts), the rules the code keeps, and where the decisions and open points are written. Use this whenever you touch engine/corpus, ai/rag or ai/arbiter, add or tune a retriever, an embedding model, the reranker, a context or the prompt, read or explain retrieval numbers, or explain a RAG concept to the maintainer — even for a quick question about a chunk or a metric.
---

# The RAG Arbiter

- What the pipeline is: `docs/design.md` §5.2 (the pipeline), §6.2 (the variants), §6.3 (the metrics). When this skill and the design disagree, the design wins: fix the skill.
- Why each choice was made, what was rejected, and what is still open: `docs/decisions/rag.md`.
- Where it stands: the Status section of `AGENTS.md`.
- The numbers: the latest evaluation in `evals/reports/<version>/dev/` (the retrieval) and `evals/answers/<version>/dev/` (the answers); `evals/extractors/<version>/dev/` (the key-fact extractors), once the labels of `evals/labels/` are all given and committed.

## How we work on it

The maintainer must be able to explain every brick of the RAG, so it is built one step at a time, together:

1. Explain the idea in a few lines, on real data: a real chunk, a real dev question, the real numbers. Tables over prose. When the maintainer checks their understanding, say exactly what is right and what is wrong.
2. For a design, answer their questions and show pseudo-code before coding. Then code it, run it, and show the numbers with one or two traced examples: a question, what came back, and why.
3. Commit only once they have read it and have no question left. Then push; they open and merge the PR themselves, so give them a ready title and description.

After a refactor, show that the output is unchanged: the same chunks, the same scores.

## The pipeline

```
question ─┬→ BM25                 → list A ┐
          └→ embedding → cosine   → list B ┘→ RRF (k = 60) → top 20
named cards + top 20 → + refs (one level) → cross-encoder reranker → context (top 10 + named cards + their refs) → prompt
```

| Step | Techniques | Code |
|---|---|---|
| Chunks, with their refs | | `engine/corpus` (Java), described in `engine/corpus/README.md` |
| Retriever | random (the floor), BM25 and its variants, dense, RRF | `ai/rag/retrievers/` |
| Expand | the cards a question names, then the refs | `ai/rag/expanders/refs/` |
| Rerank | MiniLM-L6 and Qwen3-Reranker-0.6B, cross-encoders | `ai/rag/rerankers/` |
| Context | the reranker's 10, the named cards it ranked past them, then the chunks these cards refer to; as a variant, without the refs | `ai/rag/contexts/`, run last by `ai/rag/pipeline.py` |
| Answer | the prompt and its output `{answer, citations, answerable}`, Claude Haiku 5.5 first | `ai/arbiter/generation/`, called by `ai/arbiter/arbiter.py` |
| Answer evaluation | what code checks (valid answers, answered, correct refusals, citation recall and precision, step order), then the key facts the baseline's extractor, Luna 6, reads in each answer (key facts stated, correct answers, no contradiction) | `ai/arbiter/evaluation/`, `key_fact_metrics.py` |
| Key facts | the extractors, Luna 6 and Jev, and their evaluation against reference labels | `ai/arbiter/evaluation/key_facts/` |
| Evaluation | the tree of every pipeline, scored and saved | `ai/rag/evaluation/` |

## Words that matter

| Word | Meaning here |
|---|---|
| **chunk** | one rule, one vocabulary term or one card; only its `text` is embedded, indexed and shown to the model |
| **refs** | links from a chunk to the chunks it relies on, computed at indexing (11.3.5 → 5.4.3). Used after retrieval, to bring those chunks along |
| **citations** | a field of each **dataset question**: what a correct answer must cite (the engine's rules, or the card of a factual question). The Arbiter's output has a `citations` field too |
| **relevant chunks** | a question's `citations`; one citation = one chunk id |
| **Recall@k** | the share of a question's relevant chunks among the first k ranked. Recall@10 decided until context recall replaced it |
| **context recall** | the decision metric: the share of a question's relevant chunks the prompt would hold. Recall@10 for a run that ends with a ranking; every chunk of a context otherwise, read with its number of chunks. The dev answers choose the context |
| **RR / MRR** | 1 / rank of the first relevant chunk, no cutoff; MRR is its mean. Explains, does not decide |
| **binary nDCG@k** | how high the relevant chunks sit in the first k, 0 to 1: each gains 1, worth 1 / log2(rank + 1), divided by the best ranking's sum. Explains, does not decide |
| **lexical / sparse** | BM25: exact words, no model |
| **dense / semantic** | embeddings: a model turns each text into a vector, cosine compares them |
| **bi-encoder / cross-encoder** | the embedding model encodes question and chunk apart (fast, every chunk); the reranker reads them together (precise, few candidates) |
| **query marker** | text some embedding models want before the question (Qwen3: an instruction), added at the encode call, never stored |

## The code

`ai/rag` has one package per responsibility, so that anything is found at a glance:

- `__main__.py` only parses the arguments, calls a service and prints. `indexing/` and `evaluation/` hold one service each, one per command.
- `technique.py` holds `Step` (retriever, expand, rerank, context) and `Technique`, which `Retriever`, `Expander`, `Reranker` and `ContextBuilder` extend; `hand_on` is what the next step reads of a technique's list (a retriever's top 20). Each family has its contract, a `registry.py` that names each technique, and one sub-package per technique: `retrievers/bm25/`, `retrievers/dense/`, `retrievers/fusion/`, `expanders/refs/`, `rerankers/minilm/`, `rerankers/qwen3/`, `contexts/named_cards/`. Both rerankers extend `rerankers/cross_encoder_reranker.py`. `device.py` reads `RAG_DEVICE`, where the models run. `named_cards.py` finds the cards a question names, for the expander and the contexts; `pipeline.py` runs the techniques a run's layers name, the context last: it is what the Arbiter calls, and it refuses layers that name no context.
- `baseline.py` names the baseline, its context included, the pipeline the Arbiter answers with and CI checks; `gate/` holds what CI asks of a pull request (`retrieval_inputs.py`, the files an evaluation depends on; `fresh_evaluation.py`, the check that a change commits its evaluation).
- `repository/` is where the RAG keeps things: one repository per table, a contract and its `…Postgres` implementation, with `…InMemory` fakes in the tests, and `evaluation_repository.py`, which writes the evaluation files (a bucket later).
- `evaluation/`: `evaluation_service.py` builds the tree of pipelines, `stages.py` its nodes, `retrieval_metrics.py` the metrics (each extends `RetrievalMetric` and is one entry of `RANKING_METRICS`, which scores a run that ends with a ranking, of `CONTEXT_METRICS`, which scores a run that ends with a context, or of both, as context recall is; `metric_description.py` says where its value is, its name, how it is written, what it does, how, and what it represents), `scores.py` the result of a question (`score_question`), the scores of a group of questions (`score_group`), and `GROUP_VALUE_DESCRIPTIONS`, the values only a group has, described (`list_metric_descriptions()` returns them all), `evaluation_json.py` the saved document.

Rules the code keeps:

- A contract is an `ABC` that a class extends explicitly, as in Java, not a `Protocol`: the contract shows in the class line.
- A variant is one more entry in its family's registry, and changes **one** setting.
- Method names say what they do, verb first. Loops are explicit `for` loops, not comprehensions. Never pass two lists that only line up by position (no `zip`): make one object per item where it is produced, as `EmbeddingModel.embed_chunk(chunk)` returns a `ChunkEmbedding`.
- What the answer evaluation shares with the retrieval's stays generic (`Layers`, `MetricDescription`, `Display`, `find_percentile`, `convert_metric_descriptions`, `read_code_commit`, `describe_device`); only what really is retrieval says so (`retrieval_metrics.py`).
- Every technique reads the chunks from the database, never from `ai/.corpus/chunks.jsonl`, so a run cannot mix two versions of the corpus. The evaluation reads them once; a technique makes no database call per question.
- The unit tests download no model and start no database: they use fakes (`tests/rag/retrievers/dense/conftest.py`; for the rerankers, a fake `sentence_transformers` module in `tests/rag/rerankers/conftest.py`, or a subclass whose `_load_model` returns a fake model). A real index and evaluation prove the SQL and the models, and CI runs the RAG gate on every pull request (`.github/workflows/rag-gate.yml`): a pull request that changes what retrieval depends on must commit an evaluation of its own code, and the baseline evaluated in CI is compared with the evaluation main records, failing when a run lost more than 2 points of context recall.

## The evaluation

`uv run python -m rag evaluate --description "<why>"`, from `ai/`, scores every pipeline the techniques make; `scripts/evaluate.sh` builds the index first (the `shardbound-pipeline-run` skill says how to run and check it).

- A question's relevant chunks are its `citations`. Unanswerable questions have none and are left out: 61 of the 72 dev questions count.
- **Context recall** decides, on every run: the share of the relevant chunks the prompt would hold, Recall@10 for a ranking, every chunk of a context otherwise. A context run keeps only Recall@10 and binary nDCG@10 besides it, the ranking's it cuts when that ranking holds 10 chunks or more, and its **Candidates** is the context's size; it has no recall curve. **Recall@20** is the top 20 that the expansion starts from. **Binary nDCG@10** and **MRR** explain: a relevant chunk tenth counts fully in context recall, 0.29 in nDCG. Each value says what it does, how and what it represents, and the evaluation file keeps these descriptions: a new metric is one class of `retrieval_metrics.py` with its texts, and a test fails on a value with none. **Candidates** is how many chunks a run ranks. The **recall curve**, Recall@k for every k, compares runs at the same number of chunks; its last value is the share of the relevant chunks anywhere in the list: after the expansion, the most a reranker could keep (after a retriever alone, a reranker gets only its first 20).
- One question moves a score by about 1.6 points, and a 7-question category is noise: dev gives a direction, test (596 questions) the published numbers. `--split test` never chooses anything.
- The random retriever is the floor: every pipeline must beat it.
- Each evaluation is one new file, `evals/reports/<version>/<split>/<timestamp>.json`, never overwritten. It holds the code commit (`-dirty` when a tracked file outside `evals/reports/` changed), where its models ran (`device`), why it was run, and each run named by its layers, with its scores and each question's ranking. The game server serves it as written (`GET /api/evaluations/…`). `uv run python -m rag compare <recorded> <new>` says how two evaluations differ, run by run (`rag/comparison/`).

## What each step keeps

- **Chunks** (`engine/corpus`): a rule is prefixed with the titles of its sections, read from its ID, and keeps the rulebook's Markdown; the ID itself stays out of the text. A card is a stats line, then `CardTextRenderer`'s text. A rule's refs are the numbers its text writes; a card's are read from its data (`CardRefs`, whose switches have no default), and a section number becomes all its rules. A test fails on a ref to nothing, and `DatasetCitationsTest` on a citation with no chunk.
- **BM25**: the baseline keeps stop words, which bm25s removes by default.
- **Dense retrieval**: one `LocalEmbeddingModel(name)` per entry of `LOCAL_EMBEDDING_MODELS`; the model adds its own query marker at the encode call, and loads in float32 on `RAG_DEVICE`, like the rerankers. Only the chunks whose text changed are embedded again. A change to an entity means `docker compose down -v`: the tables are never altered. The vectors are kept under the model's index key, its name and format ("qwen3-0.6b/float32"), so a change of format embeds every chunk again.
- **RRF**: a chunk scores Σ 1 / (60 + rank) over the rankings it is in; on a tie, the first rankings' order wins.
- **Refs expansion**: the candidates, each once, are the chunks of the cards the question names, then the top 20 it is handed, then the refs of all of these, one level deep. Card names are matched exactly, as whole words, on the lowercased question, the longest first, never with `re.IGNORECASE`. Vocabulary terms are never matched.
- **Reranker**: `rerank_chunks(question, chunk_ids)` returns every candidate reordered, none dropped; the context keeps the first 10. It reads the candidates, never the corpus, and loads its model on the first question, in float32 (the format in which CPU and GPU ranked 6 dev questions alike), on the CPU unless `RAG_DEVICE` names a GPU (`ai/README.md`).
- **Context**: a step with variants, one `NamedCardsContext` with one setting. `top10-plus-named-cards`: the first 10 chunks of the last step's ranking, then the cards the question names that are not among them, each once. `top10-plus-named-cards-refs`, the baseline's, chosen on the dev answers: then the chunks these cards refer to, one level deep, card by card in the question's order; the refs of the top 10's other cards are not followed. The evaluation's tree runs every pipeline with and without each context, and the answers' evaluation answers from each: the dev answers choose the Arbiter's context, not context recall alone, and never the test split's.
- **Answer** (`ai/arbiter/`, its own package): `generation/` reads no RAG type, only `ContextChunk`s, and nothing but the evaluation, `ai/arbiter/evaluation/`, imports it (`tests/arbiter/test_imports.py`). One prompt for every question, generic; Claude's structured outputs, then Pydantic, one more attempt when a reply is no answer, each failure counted; every completion cached on disk, with the time its call took. The key is read from `CLAUDE_KEY`.
- **Answer evaluation** (`ai/arbiter/evaluation/`, `python -m arbiter.evaluation`): nine metrics, one class each; six scored by code alone, one run per context and generator: valid answers, answered and correct refusals (abstention, one metric on each side of `answerable`), citation recall, citation precision (the right ids over the right and the wrong ones; a rule of the trace and a card the question names tolerated, counted neither way) and step order (the pairs of cited rules from two steps in order; a step is the rules one key event carries). A metric gives None where it does not apply, and a group's mean says how many questions it scored. Like a retrieval metric, each describes itself and the file keeps the descriptions, for the explorer; the file goes to `evals/answers/`, never `evals/reports/`, which the gate reads; the lab reads both. Three more metrics grade the outcome (`key_fact_metrics.py`, a `KeyFactMetric` family beside `AnswerMetric`, both a `QuestionMetric`): the baseline's extractor, Luna 6, reads each key fact in every answer of every run (`read_key_facts` in the evaluation service, a refusal read like any answer), and key facts stated (the share of a question's facts, averaged per question), correct answers (every fact stated) and no contradiction (none contradicted, a complement like answered so that every share reads higher is better) score the verdicts; a question with no valid answer gets 0, one with no key fact is left out. This is TREC's nugget evaluation; what an answer adds is not graded unless it contradicts a key fact. Each question keeps each fact's reading, the run its extractor; the group's cost stays the Arbiter's.
- **Key facts** (`ai/arbiter/evaluation/key_facts/`, `python -m arbiter.evaluation.key_facts`): a `KeyFactExtractor` reads one key fact in one answer, `read_fact(FactInAnswer)` through a `ReadingCache`, and gives a `FactReading`: `states`, `contradicts` or `not_mentioned`, how sure the model is when it says, the model that answered, tokens and time. `luna-6` (the baseline, a prompt and a JSON schema) and `jev` (one typed `choice` question) are one class each, with a registry, and are told the same `VERDICT_MEANINGS` and `READING_RULE`. `label` writes `evals/labels/<version>/<split>/key-facts.json` from the baseline's run in an answers' evaluation, every verdict null, filled in once and never with an extractor's verdict (on v2 dev, by three Claude Opus agents, the maintainer's choice), and `label` never writes over the file. `evaluate` scores each extractor on the labeled facts (agreement, precision and recall of "states") into `evals/extractors/`. It refuses labels with a verdict missing, uncommitted, or given under other meanings than `VERDICT_MEANINGS`: a run on part of them would show the extractors' verdicts on facts still to label. `label` refuses an answers' evaluation of another split or recorded `-dirty`, and a test checks that every labels file still holds the dataset's facts and the recorded answers. The dev error rate chooses the extractor, once: Luna 6 grades every answers' evaluation from then on, so that they stay comparable, and Jev's evaluation is kept as a comparison, never run again to switch graders. The test split only publishes the chosen one's error rate.

## Docs to keep in sync

`docs/design.md` §5.2, §6.2, §6.3 and its changelog; `docs/decisions/rag.md` for each decision taken with the maintainer; the status and commands of `AGENTS.md`; `ai/README.md`; `engine/corpus/README.md`; this skill when the code's layout or its rules change. A new `Display` value also needs its member in `MetricDisplay` (`frontend/src/app/api/evaluation.ts`), its case in `MetricCatalog` (`frontend/src/app/lab/metric-catalog.ts`) and its label in `DISPLAY_LABELS` (`frontend/src/app/lab/metric-guide.ts`); a lower-is-better one, `lowerIsBetter` and a role of the guide (`MetricRole`, `GROUPS`, `ROLES` in `frontend/src/app/lab/metric-guide-model.ts`); a new metric with an existing display needs no client change, unless it should be a column of the leaderboard: then its key goes in `LEAD_METRICS` (`frontend/src/app/lab/metrics.ts`). A new or renamed key-fact metric changes `KEY_FACT_METRICS` (`frontend/src/app/lab/answer-model.ts`), whose first one ranks the answered pipelines. A new generator or extractor needs its name in `presentation.ts`; a second generator also needs `answersFrom` and the builder's Answer model step, which know one. A new pipeline step or variant also needs an entry in the client's `frontend/src/app/lab/pipeline-model.ts` (`PIPELINE_STAGES`), for the lab to draw it, and a variant shown at a glance its name in `presentation.ts` and its description in the builder (`builder-model.ts`). The lab's film reads each step's run and the keys `recall_at.10`, `binary_ndcg_at.10`, `reciprocal_rank` and `seconds` itself (`frontend/src/app/lab/film/film-model.ts`), and its captions copy `CANDIDATE_COUNT` (`HANDED_ON`) and name each retriever family and context (`RETRIEVERS`, `CONTEXTS`, in `film-script.ts`): a new step, retriever family or context, a renamed score key or a new `CANDIDATE_COUNT` changes them too (the `shardbound-game-server` skill lists every place a new step needs).
