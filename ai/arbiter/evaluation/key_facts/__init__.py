"""
The key facts (design doc §6.3): whether an answer states each fact the engine wrote for its question. An extractor
reads one fact in one answer; the answers' evaluation grades every answer with the baseline's, and its verdicts are
measured here against the labels, reference verdicts on recorded answers.

- `fact_reading.py`: what an extractor works on, `FactInAnswer`, and what it says, `FactReading` with its `Verdict`;
  what each verdict means, the same words for every extractor and for the labels.
- `extractors/`: `KeyFactExtractor`, the contract, which keeps every reading in a `ReadingCache`; one sub-package per
  model, `luna/` (the baseline) and `jev/`, both calling their API through `json_api.py`; `registry.py` names them.
- `fact_labels.py`: the labels, reference verdicts on the facts of recorded answers; `fact_labels_json.py` their file,
  `fact_label_repository.py` where it is kept, `labeling_service.py` writes it with no verdict, to be filled in.
- `extractor_evaluation_service.py`: each extractor reads every labeled fact, `extractor_metrics.py` compares its
  verdict with the label, `extractor_scores.py` makes each fact's result and the scores of a group,
  `extractor_evaluation_json.py` and `extractor_evaluation_repository.py` save them, `report_table.py` prints.
"""
