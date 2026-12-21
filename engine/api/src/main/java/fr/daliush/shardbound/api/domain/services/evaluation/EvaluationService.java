package fr.daliush.shardbound.api.domain.services.evaluation;

import fr.daliush.shardbound.api.domain.bo.error.EvaluationException;
import fr.daliush.shardbound.api.domain.bo.evaluation.EvaluationDocument;
import fr.daliush.shardbound.api.domain.bo.evaluation.EvaluationKind;
import fr.daliush.shardbound.api.domain.ports.EvaluationPort;
import java.util.List;
import org.springframework.stereotype.Service;

/** The evaluations of a dataset split, of one kind: their timestamps to choose from, then the one chosen. */
@Service
public class EvaluationService {

    private final EvaluationPort evaluations;

    public EvaluationService(EvaluationPort evaluations) {
        this.evaluations = evaluations;
    }

    /** Oldest first; none for a split never evaluated. */
    public List<String> listTimestamps(EvaluationKind kind, String version, String split) {
        return evaluations.listTimestamps(kind, version, split);
    }

    public EvaluationDocument load(EvaluationKind kind, String version, String split, String timestamp) {
        return evaluations.find(kind, version, split, timestamp)
                .orElseThrow(() -> new EvaluationException.UnknownEvaluation(kind, version, split, timestamp));
    }
}
