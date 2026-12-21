package fr.daliush.shardbound.api.adapter.evaluation;

import fr.daliush.shardbound.api.dao.entities.evaluation.EvaluationEntity;
import fr.daliush.shardbound.api.dao.evaluation.EvaluationDao;
import fr.daliush.shardbound.api.dao.evaluation.EvaluationDaos;
import fr.daliush.shardbound.api.domain.bo.evaluation.EvaluationDocument;
import fr.daliush.shardbound.api.domain.bo.evaluation.EvaluationKind;
import fr.daliush.shardbound.api.domain.ports.EvaluationPort;
import java.util.List;
import java.util.Optional;
import org.springframework.stereotype.Component;

/** Evaluations through the DAO of their kind: entities stored, business objects out. */
@Component
public class EvaluationAdapter implements EvaluationPort {

    private final EvaluationDaos daos;

    public EvaluationAdapter(EvaluationDaos daos) {
        this.daos = daos;
    }

    @Override
    public List<String> listTimestamps(EvaluationKind kind, String version, String split) {
        return dao(kind).listTimestamps(version, split);
    }

    @Override
    public Optional<EvaluationDocument> find(EvaluationKind kind, String version, String split, String timestamp) {
        return dao(kind).find(version, split, timestamp).map(EvaluationAdapter::toDocument);
    }

    private EvaluationDao dao(EvaluationKind kind) {
        return switch (kind) {
            case RETRIEVAL -> daos.retrieval();
            case ANSWERS -> daos.answers();
            case EXTRACTORS -> daos.extractors();
        };
    }

    private static EvaluationDocument toDocument(EvaluationEntity entity) {
        return new EvaluationDocument(entity.version(), entity.split(), entity.timestamp(), entity.json());
    }
}
