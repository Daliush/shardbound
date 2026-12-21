# Shardbound

Open-source portfolio project: an invented trading card game used as a testbed for AI engineering (an MCP coach agent, a RAG and LoRA rules Arbiter, AI opponents, rigorous evaluation). Java engine and backend, Python AI layer, Angular frontend.

These instructions are for every coding agent working on the repository. `CLAUDE.md` imports them for Claude Code.

## Language

- Everything committed to this repository is in English: code, docs, comments, card data, commit messages.
- The maintainer writes to agents in French or English. Answer in the language of their message; write files in English.

## Where things are

- `docs/design.md`: design document (architecture, evaluation, roadmap, decisions).
- `docs/rules/`: game rules, the written source of truth. One file per section; start from `docs/rules/README.md`.
- `content/cards/`: one JSON file per card, plus the card schema and text templates (`content/cards/README.md`).
- `content/decks/`: one JSON file per deck, plus the deck schema (`content/decks/README.md`).
- `content/tests/`: tests for all the content above.
- `assets/art/`: the card art. `cards/<faction>/<slug>-v<n>.png` is each card's painting, with the prompt that made it; `web/<card id>.webp` is the image the game server serves (`engine/README.md`), published from the latest painting.
- `engine/`: the Java engine, a Maven multi-module build (`engine/README.md`: the modules, the game server's environment variables, Cloud Run). `engine/core` is the rules engine (no Spring: content, state, rules, views, events, determinization, bots, scenarios; its README lists the entry points and documents the scenario service); `engine/api` is the Spring Boot game server (REST, WebSocket protocol, game sessions); `engine/dataset` writes every question of the Arbiter's evaluation dataset with its answer key: scenarios from recipes, factual and deck questions, and the simple-rule and unanswerable questions written once (its README says how to add a recipe); `engine/corpus` cuts the rulebook and the cards into the chunks of the Arbiter's RAG index (its README describes a chunk).
- `ai/`: the Python AI layer, a `uv` project. `ai/dataset` words the dataset's questions with Luna 6 and splits them into dev and test; `ai/rag` is the Arbiter's RAG, its retrievers, their retrieval metrics and the contexts it hands the Arbiter; `ai/arbiter` is the Arbiter, whose `generation/` answers from that context with Claude and whose `evaluation/` scores the answers, with code and by the key facts the baseline's extractor reads in them; `evaluation/key_facts/` holds the key-fact extractors and measures them against labels (`ai/README.md`).
- `evals/datasets/<version>/`: the Arbiter's evaluation data, versioned and frozen. The final datasets are `dataset-dev.jsonl` (for tuning) and `dataset-test.jsonl` (for the published numbers); the other files are the engine's questions they come from, `manifest.json` and `hand-check.jsonl`. `evals/datasets/preview/` is a local output, ignored by git.
- `evals/reports/<version>/<split>/` and `evals/answers/<version>/<split>/`: one file per evaluation, of the retrieval and of the answers, committed. The lab reads both, the RAG's gate the first.
- `evals/labels/<version>/<split>/key-facts.json`: the key facts of the baseline's recorded answers, each with a reference verdict (on v2 dev, given by three Claude Opus agents, the maintainer's choice); `evals/extractors/<version>/<split>/`: one file per evaluation of the key-fact extractors against these labels, committed, which the lab's Grader page shows.
- `scripts/`: `build-dataset.sh` builds a dataset version from end to end, `build-index.sh` the RAG's index, `evaluate.sh` the index and then the retrieval evaluation, `publish-card-art.py` the art's web images.
- `frontend/`: the Angular test client (`frontend/README.md`: commands, code layout, Cloud Run).
- `specs/`: implementation specs. `specs/phase-2-engine.md` covers the engine, the game server and the test frontend; `specs/phase-2-examples.md` shows its payloads on a real situation.
- `.claude/skills/`: project knowledge, one folder per topic. Read the `SKILL.md` of the topic you work on; Claude Code loads it by itself.
  - `shardbound-project`: architecture, principles, roadmap.
  - `shardbound-rules`: how the rulebook works; answering and changing rules.
  - `shardbound-card-authoring`: designing and writing cards.
  - `shardbound-engine`: how the engine works and how to use it (API, resolution model, scenarios, bots, JSON).
  - `shardbound-engine-dev`: how to change the engine (workflow, design rules, recipes, tests, docs to keep in sync).
  - `shardbound-game-server`: how the game server works (sessions, protocol, several instances) and how to change it, frontend included.
  - `shardbound-content-sync`: deck rules and content formats are checked by both the Python content tests and the Java engine; what to change on each side.
  - `shardbound-rag`: the RAG Arbiter, built step by step with the maintainer: the plan, the chunks, the retrievers and their metrics, the context and the answer, the answers' metrics, the key-fact extractors, settled and open decisions.
  - `shardbound-pipeline-run`: running the Arbiter's pipeline end to end (dataset, chunks, index, the retrieval's and the answers' evaluations, the key facts' labels and the extractors' evaluation), in which order, and checking each output.

## Commands

- Content tests (card and deck schemas, card and deck rules, text templates), from `content/`: `uv run pytest`. Run them after any change to `content/`. CI runs the same command (`.github/workflows/content.yml`).
- Engine build and tests, from `engine/`: `./mvnw verify` (`mvnw.cmd verify` on Windows). Run it after any change to `engine/` or `content/`, since the engine loads the content. CI runs it too (`.github/workflows/engine.yml`).
- Bot reports, from `engine/`, on demand: `./mvnw -pl core test -Preports` (a few minutes; greedy against random and the decks' balance, printed and written to `core/target/reports/`). The default build skips them.
- Card art, from the root: `uv run scripts/publish-card-art.py` writes `assets/art/web/` from the paintings in `assets/art/cards/`. Run it after adding or replacing a painting.
- Whole game, from the root: `docker compose up --build` (client on http://localhost:4200, server on http://localhost:8080).
- Game server, from `engine/`: `./mvnw -pl api -am spring-boot:run` (http://localhost:8080).
- Evaluation dataset, from the root: `scripts/build-dataset.sh <version> --base <previous version>` runs the engine's generator, then the wording and split; it needs `LUNA_BASE_URL`, `LUNA_MODEL` and `LUNA_API_KEY` (`ai/README.md`), and `--fake` makes a dry run into `preview` without a key. A built version is frozen unless `--overwrite` is passed. The engine's step alone, from `engine/`: `./mvnw -q -pl dataset -am compile exec:java -Dexec.args=<version>`.
- The Arbiter's chunks, from `engine/`: `./mvnw -q -pl corpus -am compile exec:java` writes `ai/.corpus/chunks.jsonl` (not committed: it is derived from the rulebook and the cards), the handoff that only `python -m rag index` reads.
- The RAG's dense index, from the root: `scripts/build-index.sh` writes the chunks (Java), starts the database (`docker compose up -d --wait db`, Postgres with pgvector) and embeds the changed chunks (`uv run python -m rag index`); it needs JDK 21, uv and Docker, and the first run downloads the embedding model (`ai/README.md`).
- Retrieval metrics, from `ai/`: `uv run python -m rag evaluate --description "<why>" [retriever…] [--expanders expander…] [--rerankers reranker…] [--contexts context…]` scores every pipeline the techniques named make (each retriever, expanded or not, reranked or not, each of these with and without each context; every technique by default, none with a flag alone), on the dev questions of the latest dataset, v2 unless `--version` says otherwise (context recall, the decision metric: the share of the cited chunks the prompt would hold, Recall@10 for a run that ends with a ranking; then Recall@10, Recall@20, binary nDCG@10 and @20, MRR and the number of candidates, a run that ends with a context keeping only Recall@10 and nDCG@10 of them, by category, each described in the file by the code that computes it; the file also keeps the recall curve of a ranking) and saves them as one new file, `evals/reports/<version>/<split>/<timestamp>.json`, each run named by its layers (`retriever`, `expand`, `rerank`, `context`, `answer`), which the game server serves to the benchmark explorer (`GET /api/evaluations/…`); every retriever reads the indexed chunks from the database, never `ai/.corpus/chunks.jsonl`, so build the index first. `--split test` only for the published numbers. The models run on the CPU unless `RAG_DEVICE` names a GPU (`ai/README.md`: the GPU build of torch and its settings); on the CPU, Qwen3-Reranker takes about 50 s a question, so name the rerankers or use the GPU.
- The RAG gate, in CI only, on every pull request (`.github/workflows/rag-gate.yml`). "Evaluation is fresh", required: a pull request that changes a file retrieval depends on (`ai/rag/gate/retrieval_inputs.py`) commits an evaluation recorded at a clean commit with those files as it has them, holding a run of the baseline; from `ai/`, `uv run python -m rag check-evaluation` runs it locally. "Context recall against main", not required: it evaluates the baseline (`ai/rag/baseline.py`) on the CPU and compares it with the evaluation main records, failing when a run lost more than 2 points of context recall (of Recall@10 against an evaluation recorded before context recall), a drop the maintainer may accept. So every pull request that touches retrieval records a new evaluation (`scripts/evaluate.sh`), from a branch up to date with main.
- Two evaluations compared, from `ai/`: `uv run python -m rag compare <recorded> <new> [--max-drop <points>]` prints each run's context recall and number of chunks in both (Recall@10 against an evaluation recorded before context recall) and the questions it ranks differently; with `--max-drop`, it fails when a run's context recall lost more points.
- The retrieval evaluation end to end, from the root: `scripts/evaluate.sh --description "<why>" [retriever…] [--expanders expander…] [--rerankers reranker…] [--contexts context…] [--version <v>] [--split dev|test]` runs `build-index.sh`, then `rag evaluate` with these arguments; it needs Docker running (`shardbound-pipeline-run` skill).
- Paths cited by the agents' instructions, from the root: `python3 scripts/check-doc-paths.py` (`python` on Windows) checks that every path `AGENTS.md`, `CLAUDE.md` and `.claude/` cite exists. Run it after renaming, moving or deleting a file, or editing those docs. CI runs it on every push (`.github/workflows/docs.yml`).
- One question to the Arbiter, from `ai/`: `uv run python -m arbiter ask "<question>"` prints the context the baseline's pipeline gives, then Claude Haiku 5.5's answer, citations, tokens and time. It needs the index built, the database running (`docker compose up -d --wait db`) and Claude's key in `CLAUDE_KEY`; its models run on the CPU unless `RAG_DEVICE` names a GPU; every completion is kept in `ai/.cache/arbiter/`, so asking again costs nothing.
- The answers' evaluation, from `ai/`: `uv run python -m arbiter.evaluation --description "<why>" [generator…] [--contexts context…] [--version <v>] [--split dev|test]` asks the Arbiter every question of the split, from each context of the baseline's ranking (every context by default, one run per context and generator), then scores each answer with code (valid answers, answered, correct refusals, citation recall and precision, step order, tokens, cost, latency), and with the key facts the baseline's extractor, Luna 6, reads in it (key facts stated, correct answers, no contradiction), and saves one new file, `evals/answers/<version>/<split>/<timestamp>.json`. It needs what `arbiter ask` needs, and `LUNA_BASE_URL` and `LUNA_API_KEY` for a fact not yet read; a cached answer or reading costs nothing. `--split test` only for the published numbers.
- The key facts, from `ai/`: `uv run python -m arbiter.evaluation.key_facts label [--answers <version>/<split>/<timestamp>.json] [--version <v>] [--split dev|test]` writes `evals/labels/<version>/<split>/key-facts.json`, the key facts of the answers the baseline recorded (in the split's newest answers' evaluation by default), each with a null verdict to fill in, never with an extractor's; it never writes over a labels file. `uv run python -m arbiter.evaluation.key_facts evaluate --description "<why>" [extractor…] [--version <v>] [--split dev|test]`, once every verdict is given and the labels committed, asks each key-fact extractor (`luna-6`, the baseline, with `LUNA_BASE_URL` and `LUNA_API_KEY`; `jev`, with `JEV_KEY`) for its verdict on every labeled fact, scores it against the label (agreement, precision and recall of "states", tokens, cost, latency) and saves one new file, `evals/extractors/<version>/<split>/<timestamp>.json`; every reading is kept in `ai/.cache/key-facts/`. The extractor is chosen on dev; `--split test` only to publish the chosen extractor's error rate.
- AI tests, from `ai/`: `uv run pytest`. Run them after any change to `ai/` or `evals/`; they call no model. CI runs them (`.github/workflows/ai.yml`).
- Test client, from `frontend/`: `npm start` (http://localhost:4200, proxies `/api` and `/ws` to the server), `npm test` (unit tests, once), `npm run build`. Run the tests and the build after any change to `frontend/`. CI runs them (`.github/workflows/frontend.yml`).

## Commits

This repository is a portfolio: its history is read by recruiters. Follow a light version of Conventional Commits:

- Subject: `type(scope): summary`, in the imperative mood ("Add", not "Added"), no trailing period, 72 characters max.
- Types: `feat` (new game content or behavior), `fix`, `test`, `docs`, `ci`, `refactor`, `chore`.
- Scope: the area touched, e.g. `rules`, `cards`, `decks`, `content`, `engine`, `ai`, `skills`.
- Body: explain why the change is made and the decisions behind it; the diff already shows what changed. Wrap lines at 72 characters.
- One logical change per commit. New cards, a new format, and a docs-only update are separate commits. Tests go in the same commit as the code or content they cover, so every commit passes CI.
- Commits made with a coding agent end with a `Co-Authored-By:` trailer for it: the agentic workflow is part of what the project shows.
- `scripts/check-commit-message.sh` checks the subject and the line lengths. Turn it on once per clone with `git config core.hooksPath .githooks`, so that git runs it at each commit; CI checks every commit of a pull request (`.github/workflows/commits.yml`).

Example:

```
test(content): add card test suite and run it in CI

Validates every card against the schema, checks the rules the schema
can't express and makes sure every effect has a text template, so a
bad card can't reach the engine or the RAG index.
```

## Working agreements

- Game and product decisions belong to the maintainer. Propose with a recommendation, and number your questions so they can be answered point by point. If a gap must be filled, mark it *(proposed)*.
- Rule IDs are stable: never renumber them.
- Keep the docs in sync: a decision that changes the design updates `docs/design.md` (and its changelog); a rule change also updates `docs/rules/12-open-points.md`.
- Evaluation answer keys come from the engine or the card data, never from a hand or an LLM. An LLM may word a question, never its answer (`docs/design.md` §6.1). A test set is never used to tune anything.

## Status

This section is the only place that says where the project stands: the skills and the other docs point here.

Phase 2 of the roadmap (`docs/design.md` §11) is done, built in the five slices of `specs/phase-2-engine.md` §17. `engine/core` plays every rule, effect and keyword of the rulebook, with a rule trace, player views, a scenario service and two bots (`random`, and `greedy`, which never sees hidden cards). `engine/api` serves REST and the WebSocket protocol on sessions built for several instances. `frontend/` plays a game in the browser.

Phase 3, the RAG Arbiter (`docs/design.md` §5.2 and §6), is in progress, built step by step with the maintainer (`shardbound-rag` skill):

- Done: the evaluation dataset v2 (668 questions worded by Luna 6, split into dev and test, every answer key from the engine or the card data); the chunks (`engine/corpus`: 130 rules, 13 vocabulary terms, 48 cards, with their refs); the retrieval metrics (context recall, the decision metric, then Recall@k, binary nDCG@k and MRR, each a class that describes itself); and the pipeline's four steps: BM25 and dense retrieval fused by RRF, the refs expansion, the MiniLM-L6 cross-encoder reranker, with Qwen3-Reranker-0.6B as a variant, and the context, the reranker's 10 chunks, the cards the question names and the chunks these cards refer to, with the same without the refs as a variant; every model runs in float32, on a GPU when `RAG_DEVICE` names one. On v2 dev, the reranker puts 71.1% of the cited chunks in its first 10; the context holds 84.9% of them in 19.7 chunks on average. Qwen3-Reranker ties MiniLM-L6 (70.7%) at ten times the latency. Each evaluation is saved as a file, and the client's benchmark lab shows every run and explains every score from the file. The Arbiter answers (`ai/arbiter`): Claude Haiku 5.5 writes `{answer, citations, answerable}` from the context, with structured outputs. Code scores the answers (`ai/arbiter/evaluation`), each metric a class that describes itself: on the 72 v2 dev questions, every reply is a valid answer, the Arbiter refuses all 11 questions that have no answer and 1.6% of the others, and the answers cite 82.6% of what they must (70.4% without the named cards' refs); 62.9% of what they cite, the tolerated ids left out, is in the answer key, and 90.9% of the pairs of steps the 15 scenario answers cite are in order. An answer costs $0.00045 and takes 2.4 s (p50). The key-fact extractors (`ai/arbiter/evaluation/key_facts`): Luna 6, the grader, and Jev, compared with it once, each read one key fact in one answer and say whether the answer states it, contradicts it or does not mention it; `evals/labels/v2/dev/key-facts.json` labels the 156 key facts of the baseline's 61 answerable dev answers, by three Claude Opus agents who agreed on 145, the rest settled by a fourth reading. Against these labels (`evals/extractors/v2/dev/2026-12-13T22-24-41Z.json`), Luna 6 gives the same verdict on 94.2% of the facts and 96.9% of what it reads as stated is (Jev: 91.7% and 94.0%, at half the cost and eight times faster); both find 99.2% of the stated facts. The answers' evaluation grades every answer by its key facts, as Luna 6 reads them: key facts stated, averaged per question, correct answers and no contradiction: on v2 dev (`evals/answers/v2/dev/2026-12-13T22-26-11Z.json`), the baseline's answers state 86.4% of their key facts, 72.1% are correct and 91.8% contradict none, against 83.9%, 65.6% and 91.8% without the named cards' refs. The lab shows these answers' scores beside the retrieval's, and a page on why Luna 6 grades them.
- Next: the answer comparator of the benchmark explorer (§8.2): one question, and the answers side by side.
