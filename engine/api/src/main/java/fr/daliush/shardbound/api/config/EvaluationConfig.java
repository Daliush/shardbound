package fr.daliush.shardbound.api.config;

import fr.daliush.shardbound.api.dao.evaluation.DatasetDao;
import fr.daliush.shardbound.api.dao.evaluation.DatasetDaoFile;
import fr.daliush.shardbound.api.dao.evaluation.EvaluationDaoFile;
import fr.daliush.shardbound.api.dao.evaluation.EvaluationDaos;
import java.nio.file.Path;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/**
 * The evaluations' stores, folders read at every request, each the repository's unless its property says otherwise:
 * the retrieval's in {@code evals/reports} ({@code shardbound.reports-dir}), the answers' in {@code evals/answers}
 * ({@code shardbound.answers-dir}), the key-fact extractors' in {@code evals/extractors}
 * ({@code shardbound.extractors-dir}), and the datasets in {@code evals/datasets} ({@code shardbound.datasets-dir}).
 * Buckets will take their place when the server runs online.
 */
@Configuration(proxyBeanMethods = false)
class EvaluationConfig {

    private static final Path REPORTS = Path.of("evals", "reports");
    private static final Path ANSWERS = Path.of("evals", "answers");
    private static final Path EXTRACTORS = Path.of("evals", "extractors");
    private static final Path DATASETS = Path.of("evals", "datasets");

    @Bean
    EvaluationDaos evaluationDaos(ShardboundProperties properties) {
        return new EvaluationDaos(
                new EvaluationDaoFile(RepositoryFolders.find(properties.reportsDir(), REPORTS,
                        "shardbound.reports-dir")),
                new EvaluationDaoFile(RepositoryFolders.find(properties.answersDir(), ANSWERS,
                        "shardbound.answers-dir")),
                new EvaluationDaoFile(RepositoryFolders.find(properties.extractorsDir(), EXTRACTORS,
                        "shardbound.extractors-dir")));
    }

    @Bean
    DatasetDao datasetDao(ShardboundProperties properties) {
        return new DatasetDaoFile(RepositoryFolders.find(properties.datasetsDir(), DATASETS,
                "shardbound.datasets-dir"));
    }
}
