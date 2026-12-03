package com.sundu.api.storage;

import com.sundu.api.analysis.Analysis;
import com.sundu.api.analysis.AnalysisRepository;
import com.sundu.api.auth.CurrentUser;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.UUID;

@RestController
@RequestMapping("/api")
public class StorageController {
    public record StorageItem(
            UUID id,
            UUID tankId,
            String filename,
            String status,
            long fileSizeBytes,
            String viewType,
            String fishName,
            Instant createdAt,
            Instant deletedAt,
            Instant purgeAt,
            String errorMessage
    ) {}

    public record StorageOverview(
            long quotaBytes,
            long usedBytes,
            long activeBytes,
            long recycleBinBytes,
            long availableBytes,
            List<StorageItem> videos,
            List<StorageItem> recycleBin
    ) {}

    private static final Duration RECYCLE_RETENTION = Duration.ofDays(7);

    private final AnalysisRepository analyses;
    private final long quotaBytes;

    public StorageController(
            AnalysisRepository analyses,
            @Value("${sundu.storage.quota-bytes:524288000}") long quotaBytes
    ) {
        this.analyses = analyses;
        this.quotaBytes = quotaBytes;
    }

    @GetMapping("/storage")
    @Transactional(readOnly = true)
    public StorageOverview overview(Authentication authentication) {
        CurrentUser user = currentUser(authentication);
        List<Analysis> all = analyses.findAllByUserIdOrderByCreatedAtDesc(user.id());

        List<Analysis> deleted = all.stream().filter(item -> "DELETED".equals(item.status)).toList();
        List<Analysis> active = all.stream().filter(item -> !"DELETED".equals(item.status)).toList();

        long usedBytes = all.stream().mapToLong(item -> item.fileSizeBytes).sum();
        long activeBytes = active.stream().mapToLong(item -> item.fileSizeBytes).sum();
        long recycleBytes = deleted.stream().mapToLong(item -> item.fileSizeBytes).sum();

        return new StorageOverview(
                quotaBytes,
                usedBytes,
                activeBytes,
                recycleBytes,
                Math.max(0, quotaBytes - usedBytes),
                active.stream().map(StorageController::view).toList(),
                deleted.stream().map(StorageController::view).toList()
        );
    }

    @GetMapping("/storage/recycle-bin")
    @Transactional(readOnly = true)
    public List<StorageItem> recycleBin(Authentication authentication) {
        CurrentUser user = currentUser(authentication);
        return analyses.findAllByUserIdOrderByCreatedAtDesc(user.id()).stream()
                .filter(item -> "DELETED".equals(item.status))
                .map(StorageController::view)
                .toList();
    }

    @DeleteMapping("/videos/{analysisId}")
    @Transactional
    public StorageItem moveToRecycleBin(@PathVariable UUID analysisId, Authentication authentication) {
        CurrentUser user = currentUser(authentication);
        Analysis analysis = analyses.findByIdAndUserIdForUpdate(analysisId, user.id())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Video not found"));

        if ("DELETED".equals(analysis.status)) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "This video is already in the recycle bin");
        }

        Instant now = Instant.now();
        analysis.deletedFromStatus = analysis.status;
        analysis.status = "DELETED";
        analysis.deletedAt = now;
        analysis.purgeAt = now.plus(RECYCLE_RETENTION);
        analysis.updatedAt = now;
        return view(analysis);
    }

    @PostMapping("/videos/{analysisId}/restore")
    @Transactional
    public StorageItem restore(@PathVariable UUID analysisId, Authentication authentication) {
        CurrentUser user = currentUser(authentication);
        Analysis analysis = analyses.findByIdAndUserIdForUpdate(analysisId, user.id())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Video not found"));

        if (!"DELETED".equals(analysis.status)) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "This video is not in the recycle bin");
        }
        if (analysis.purgeAt == null || !analysis.purgeAt.isAfter(Instant.now())) {
            throw new ResponseStatusException(HttpStatus.GONE, "The recycle period has expired");
        }

        String previousStatus = analysis.deletedFromStatus;
        if ("QUEUED".equals(previousStatus) || "RUNNING".equals(previousStatus)) {
            analysis.status = "QUEUED";
            analysis.progress = 0;
            analysis.attemptCount = 0;
        } else if ("UPLOADING".equals(previousStatus)) {
            analysis.status = "FAILED";
            analysis.errorMessage = "The incomplete upload was restored as a record. Upload the video again to analyse it.";
        } else if ("DONE".equals(previousStatus) || "FAILED".equals(previousStatus)) {
            analysis.status = previousStatus;
        } else {
            analysis.status = "FAILED";
        }

        analysis.deletedFromStatus = null;
        analysis.deletedAt = null;
        analysis.purgeAt = null;
        analysis.updatedAt = Instant.now();
        return view(analysis);
    }

    private static CurrentUser currentUser(Authentication authentication) {
        if (authentication == null || !(authentication.getPrincipal() instanceof CurrentUser user)) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
        }
        return user;
    }

    private static StorageItem view(Analysis analysis) {
        return new StorageItem(
                analysis.id,
                analysis.tank.id,
                analysis.originalFilename,
                analysis.status,
                analysis.fileSizeBytes,
                analysis.viewType,
                analysis.fishName,
                analysis.createdAt,
                analysis.deletedAt,
                analysis.purgeAt,
                analysis.errorMessage
        );
    }
}
