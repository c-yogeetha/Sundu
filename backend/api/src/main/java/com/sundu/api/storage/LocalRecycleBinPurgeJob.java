package com.sundu.api.storage;

import com.sundu.api.analysis.Analysis;
import com.sundu.api.analysis.AnalysisRepository;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;

@Component
@ConditionalOnProperty(name = "sundu.storage.mode", havingValue = "local", matchIfMissing = true)
public class LocalRecycleBinPurgeJob {
    private static final Logger log = LoggerFactory.getLogger(LocalRecycleBinPurgeJob.class);

    private final AnalysisRepository analyses;
    private final Path localStorage;

    public LocalRecycleBinPurgeJob(
            AnalysisRepository analyses,
            @Value("${sundu.storage.root:./storage}") String storageRoot
    ) {
        this.analyses = analyses;
        this.localStorage = Path.of(storageRoot).toAbsolutePath().normalize();
    }

    @Scheduled(
            fixedDelayString = "${sundu.storage.purge-interval-ms:3600000}",
            initialDelayString = "${sundu.storage.purge-initial-delay-ms:60000}"
    )
    @Transactional
    public void purgeExpired() {
        for (Analysis analysis : analyses.findAllByStatusAndPurgeAtLessThanEqualOrderByPurgeAtAsc(
                "DELETED", Instant.now())) {
            try {
                deleteLocal(analysis.storedFilename);
                if (analysis.annotatedObjectKey != null && !analysis.annotatedObjectKey.isBlank()) {
                    deleteLocal(analysis.annotatedObjectKey);
                }
                analyses.delete(analysis);
                log.info("Permanently purged local Sundu video {}", analysis.id);
            } catch (Exception exception) {
                log.warn("Could not purge local Sundu video {}", analysis.id, exception);
            }
        }
    }

    private void deleteLocal(String key) throws Exception {
        Path object = localStorage.resolve(key).normalize();
        if (!object.startsWith(localStorage)) {
            throw new IllegalArgumentException("Invalid local storage object key");
        }
        Files.deleteIfExists(object);
    }
}
