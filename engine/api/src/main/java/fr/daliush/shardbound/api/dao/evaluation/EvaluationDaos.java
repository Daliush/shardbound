package fr.daliush.shardbound.api.dao.evaluation;

/**
 * The evaluations' stores, one per kind of evaluation: the retrieval's reports, the answers' and the key-fact
 * extractors'.
 */
public record EvaluationDaos(EvaluationDao retrieval, EvaluationDao answers, EvaluationDao extractors) {
}
