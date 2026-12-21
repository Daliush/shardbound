package fr.daliush.shardbound.api.domain.bo.error;

import fr.daliush.shardbound.api.domain.bo.evaluation.EvaluationKind;

/** A request for an evaluation or its dataset that the evaluation services refuse. */
public abstract sealed class EvaluationException extends RuntimeException {

    private EvaluationException(String message) {
        super(message);
    }

    /** No evaluation of this kind and dataset split ran at this time. */
    public static final class UnknownEvaluation extends EvaluationException {
        public UnknownEvaluation(EvaluationKind kind, String version, String split, String timestamp) {
            super("Unknown " + kind.noun() + ": " + version + "/" + split + "/" + timestamp);
        }
    }

    /** No dataset of this version has this split. */
    public static final class UnknownDataset extends EvaluationException {
        public UnknownDataset(String version, String split) {
            super("Unknown dataset: " + version + "/" + split);
        }
    }
}
