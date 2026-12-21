package fr.daliush.shardbound.api.domain.bo.evaluation;

/**
 * What an evaluation scores, each kind saved apart: the retrieval's pipelines, the answers the Arbiter writes from
 * their context, or the key-fact extractors that grade these answers against labels.
 */
public enum EvaluationKind {

    RETRIEVAL("evaluation"),
    ANSWERS("answers' evaluation"),
    EXTRACTORS("extractors' evaluation");

    private final String noun;

    EvaluationKind(String noun) {
        this.noun = noun;
    }

    /** How a message names an evaluation of this kind. */
    public String noun() {
        return noun;
    }
}
