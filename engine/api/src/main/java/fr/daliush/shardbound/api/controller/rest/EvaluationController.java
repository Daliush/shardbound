package fr.daliush.shardbound.api.controller.rest;

import fr.daliush.shardbound.api.domain.bo.evaluation.EvaluationKind;
import fr.daliush.shardbound.api.domain.services.evaluation.EvaluationService;
import java.util.List;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * The Arbiter's evaluations for the benchmark explorer, each kind under its own path: the retrieval's, the answers'
 * and the key-fact extractors'. For each, a dataset split's timestamps, oldest first as {@code 2026-10-15T10-42-07Z},
 * then one evaluation, the document as the evaluation wrote it.
 */
@RestController
@RequestMapping("/api")
public class EvaluationController {

    private final EvaluationService evaluations;

    public EvaluationController(EvaluationService evaluations) {
        this.evaluations = evaluations;
    }

    @GetMapping("/evaluations/{version}/{split}")
    public List<String> listRetrievalTimestamps(@PathVariable String version, @PathVariable String split) {
        return evaluations.listTimestamps(EvaluationKind.RETRIEVAL, version, split);
    }

    /** The retrieval's runs by layer, their scores and each question's result. */
    @GetMapping(value = "/evaluations/{version}/{split}/{timestamp}", produces = MediaType.APPLICATION_JSON_VALUE)
    public String findRetrievalEvaluation(@PathVariable String version, @PathVariable String split,
                                          @PathVariable String timestamp) {
        return evaluations.load(EvaluationKind.RETRIEVAL, version, split, timestamp).json();
    }

    @GetMapping("/answer-evaluations/{version}/{split}")
    public List<String> listAnswerTimestamps(@PathVariable String version, @PathVariable String split) {
        return evaluations.listTimestamps(EvaluationKind.ANSWERS, version, split);
    }

    /** The answers' runs by layer, their generator and grader, their scores and each question's answer. */
    @GetMapping(value = "/answer-evaluations/{version}/{split}/{timestamp}",
            produces = MediaType.APPLICATION_JSON_VALUE)
    public String findAnswerEvaluation(@PathVariable String version, @PathVariable String split,
                                       @PathVariable String timestamp) {
        return evaluations.load(EvaluationKind.ANSWERS, version, split, timestamp).json();
    }

    @GetMapping("/extractor-evaluations/{version}/{split}")
    public List<String> listExtractorTimestamps(@PathVariable String version, @PathVariable String split) {
        return evaluations.listTimestamps(EvaluationKind.EXTRACTORS, version, split);
    }

    /** Each extractor's scores against the labels, and its verdict on each labeled fact. */
    @GetMapping(value = "/extractor-evaluations/{version}/{split}/{timestamp}",
            produces = MediaType.APPLICATION_JSON_VALUE)
    public String findExtractorEvaluation(@PathVariable String version, @PathVariable String split,
                                          @PathVariable String timestamp) {
        return evaluations.load(EvaluationKind.EXTRACTORS, version, split, timestamp).json();
    }
}
