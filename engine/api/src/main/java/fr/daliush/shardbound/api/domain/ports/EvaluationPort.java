package fr.daliush.shardbound.api.domain.ports;

import fr.daliush.shardbound.api.domain.bo.evaluation.EvaluationDocument;
import fr.daliush.shardbound.api.domain.bo.evaluation.EvaluationKind;
import java.util.List;
import java.util.Optional;

/** What the domain needs to read the Arbiter's evaluations, whatever stores them. */
public interface EvaluationPort {

    /** The timestamps of a dataset split's evaluations of this kind, oldest first. */
    List<String> listTimestamps(EvaluationKind kind, String version, String split);

    Optional<EvaluationDocument> find(EvaluationKind kind, String version, String split, String timestamp);
}
