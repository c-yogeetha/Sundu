package com.sundu.api.analysis;

import com.sundu.api.auth.CurrentUser;
import com.sundu.api.auth.User;
import com.sundu.api.auth.UserRepository;
import com.sundu.api.storage.R2ObjectStorage;
import com.sundu.api.worker.EmbeddedWorkerProcess;
import com.sundu.api.media.VideoProbeService;
import com.sundu.api.tank.Tank;
import com.sundu.api.tank.TankRepository;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;
import jakarta.validation.constraints.Size;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

import java.io.IOException;
import java.math.BigDecimal;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.time.Instant;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

@RestController
@RequestMapping("/api/analyses")
public class UploadIntentController {
    private static final Logger log = LoggerFactory.getLogger(UploadIntentController.class);
    private static final long MAX_BYTES = 50L * 1024 * 1024;
    private static final Duration PUT_LIFETIME = Duration.ofMinutes(15);
    private static final Duration GET_LIFETIME = Duration.ofMinutes(10);

    private final AnalysisRepository analyses;
    private final TankRepository tanks;
    private final UserRepository users;
    private final R2ObjectStorage storage;
    private final VideoProbeService videoProbe;
    private final ObjectProvider<EmbeddedWorkerProcess> embeddedWorker;
    private final long quotaBytes;

    public UploadIntentController(
            AnalysisRepository analyses,
            TankRepository tanks,
            UserRepository users,
            R2ObjectStorage storage,
            VideoProbeService videoProbe,
            ObjectProvider<EmbeddedWorkerProcess> embeddedWorker,
            @org.springframework.beans.factory.annotation.Value("${sundu.storage.quota-bytes:524288000}") long quotaBytes) {
        this.analyses = analyses;
        this.tanks = tanks;
        this.users = users;
        this.storage = storage;
        this.videoProbe = videoProbe;
        this.embeddedWorker = embeddedWorker;
        this.quotaBytes = quotaBytes;
    }

    public record UploadIntentRequest(
            @NotBlank @Size(max = 255) String filename,
            @NotBlank @Size(max = 100) String contentType,
            @Positive long fileSizeBytes,
            @NotNull UUID tankId,
            @NotBlank String viewType,
            @Size(max = 80) String fishName,
            Boolean seenBefore
    ) {}

    public record UploadIntentResponse(
            UUID analysisId,
            String status,
            String objectKey,
            String uploadUrl,
            Instant expiresAt,
            Map<String, String> requiredHeaders,
            String message
    ) {}

    @PostMapping("/upload-intents")
    @Transactional
    public ResponseEntity<?> createUploadIntent(@Valid @RequestBody UploadIntentRequest request,
                                                Authentication authentication) {
        if (!storage.isEnabled()) {
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE,
                    "Direct-to-cloud uploads are not enabled on this environment");
        }

        CurrentUser current = currentUser(authentication);
        if (request.fileSizeBytes() > MAX_BYTES) {
            throw new ResponseStatusException(HttpStatus.PAYLOAD_TOO_LARGE,
                    "Videos must be 50 MB or smaller");
        }
        if (!Set.of("side", "top").contains(request.viewType())) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                    "View type must be side or top");
        }

        String safeName = safeFilename(request.filename());
        String extension = extensionOf(safeName);
        String contentType = expectedContentType(extension);
        if (contentType == null || !contentType.equalsIgnoreCase(request.contentType().trim())) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                    "Supported video types are MP4, MOV and WebM. The file type must match its extension.");
        }

        Tank tank = tanks.findByIdAndUserId(request.tankId(), current.id())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Tank not found"));

        // Lock the account row while reserving quota so parallel upload intents cannot overbook storage.
        User owner = users.findByIdForUpdate(current.id())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.UNAUTHORIZED));

        Instant tenMinutesAgo = Instant.now().minus(Duration.ofMinutes(10));
        if (analyses.countByUserIdAndCreatedAtAfter(current.id(), tenMinutesAgo) >= 5) {
            throw new ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS,
                    "Please wait before uploading another video");
        }

        // Include recycle-bin items until their R2/local object is physically purged.
        long used = analyses.sumFileSizeBytesByUserId(current.id());
        if (used + request.fileSizeBytes() > quotaBytes) {
            throw new ResponseStatusException(HttpStatus.INSUFFICIENT_STORAGE,
                    "Your video storage quota is full. Permanently remove an older clip first.");
        }
        String objectKey = "pending/" + UUID.randomUUID() + "." + extension;
        Instant expiresAt = Instant.now().plus(PUT_LIFETIME);
        String fishName = request.fishName() == null || request.fishName().isBlank()
                ? null : request.fishName().trim();
        Analysis analysis = new Analysis(owner, tank, safeName, objectKey, request.viewType(),
                fishName, Boolean.TRUE.equals(request.seenBefore()), null, request.fileSizeBytes(), "UPLOADING");
        analysis.uploadExpiresAt = expiresAt;
        analyses.save(analysis);

        String url = storage.presignPut(objectKey, contentType, PUT_LIFETIME);
        return ResponseEntity.status(HttpStatus.CREATED).body(new UploadIntentResponse(
                analysis.id, analysis.status, objectKey, url, expiresAt,
                Map.of("Content-Type", contentType),
                "Upload directly to secure video storage, then confirm the upload."
        ));
    }

    @PostMapping("/{id}/complete")
    @Transactional(noRollbackFor = ResponseStatusException.class)
    public ResponseEntity<?> completeUpload(@PathVariable UUID id, Authentication authentication) {
        CurrentUser current = currentUser(authentication);
        Analysis analysis = analyses.findByIdAndUserIdForUpdate(id, current.id())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Analysis not found"));

        if (!"UPLOADING".equals(analysis.status)) {
            throw new ResponseStatusException(HttpStatus.CONFLICT,
                    "This upload is no longer waiting for a file");
        }
        if (analysis.uploadExpiresAt == null || analysis.uploadExpiresAt.isBefore(Instant.now())) {
            failUploadAndDeleteObject(analysis, "The upload link expired. Start a new upload.");
            throw new ResponseStatusException(HttpStatus.GONE,
                    "The upload link expired. Start a new upload.");
        }

        long actualSize;
        try {
            actualSize = storage.sizeOf(analysis.storedFilename);
        } catch (Exception exception) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                    "The uploaded video was not found in storage. Upload it before continuing.");
        }

        if (actualSize != analysis.fileSizeBytes || actualSize <= 0 || actualSize > MAX_BYTES) {
            failUploadAndDeleteObject(analysis, "The uploaded file size did not match the requested upload.");
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                    "The uploaded file size did not match. Please choose the video again.");
        }

        Path temporaryFile = null;
        BigDecimal duration;
        try {
            temporaryFile = storage.downloadToTemp(analysis.storedFilename);
            duration = videoProbe.probeDuration(temporaryFile);
        } catch (Exception exception) {
            deleteTemporaryFile(temporaryFile);
            log.warn("Could not read uploaded video for analysis {}", analysis.id, exception);
            failUploadAndDeleteObject(analysis, "The uploaded video could not be read.");
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                    "This video could not be read. Try a valid MP4, MOV or WebM clip.");
        }

        if (duration.compareTo(BigDecimal.ZERO) <= 0
                || duration.compareTo(BigDecimal.valueOf(60)) > 0) {
            deleteTemporaryFile(temporaryFile);
            failUploadAndDeleteObject(analysis, "Videos must be longer than zero and no more than 60 seconds.");
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                    "Videos must be longer than zero and no more than 60 seconds");
        }

        String pendingKey = analysis.storedFilename;
        String finalKey = "analyses/" + analysis.id + "/original."
                + extensionOf(analysis.originalFilename);
        try {
            // Never let the still-valid presigned PUT URL modify a queued analysis.
            try {
                storage.copy(pendingKey, finalKey);
            } catch (Exception copyException) {
                // Some S3-compatible providers accept PUT/GET/HEAD but reject CopyObject.
                // The already-verified local file provides a safe PUT-based promotion fallback.
                log.warn("Storage-side copy failed for analysis {}; retrying promotion with PUT",
                        analysis.id, copyException);
                storage.uploadFromFile(finalKey, temporaryFile,
                        expectedContentType(extensionOf(analysis.originalFilename)));
            }
        } catch (Exception exception) {
            log.error("Could not finalise uploaded video for analysis {}", analysis.id, exception);
            throw new ResponseStatusException(HttpStatus.BAD_GATEWAY,
                    "The uploaded video could not be finalised in secure storage. Please retry.", exception);
        } finally {
            deleteTemporaryFile(temporaryFile);
        }

        try {
            storage.delete(pendingKey);
        } catch (Exception exception) {
            // The final object is immutable from the browser's point of view. A pending/ R2
            // lifecycle rule removes this temporary copy once its presigned URL has expired.
            log.warn("Could not immediately remove pending upload object for analysis {}", analysis.id, exception);
        }

        analysis.storedFilename = finalKey;
        analysis.durationSeconds = duration;
        analysis.status = "QUEUED";
        analysis.progress = 0;
        analysis.uploadExpiresAt = null;
        analysis.updatedAt = Instant.now();
        analyses.save(analysis);

        // The database transaction must commit before the worker is woken, otherwise
        // it could poll before this newly queued row becomes visible.
        EmbeddedWorkerProcess workerProcess = embeddedWorker.getIfAvailable();
        if (workerProcess != null && TransactionSynchronizationManager.isSynchronizationActive()) {
            TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization() {
                @Override
                public void afterCommit() {
                    workerProcess.wake();
                }
            });
        }

        return ResponseEntity.accepted().body(Map.of(
                "analysisId", analysis.id,
                "status", analysis.status,
                "progress", analysis.progress,
                "message", "Video verified. It has been added to the analysis queue."
        ));
    }

    @GetMapping("/{id}/annotated-video-url")
    public ResponseEntity<?> getAnnotatedVideoUrl(@PathVariable UUID id, Authentication authentication) {
        CurrentUser current = currentUser(authentication);
        Analysis analysis = analyses.findByIdAndUserId(id, current.id())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Analysis not found"));
        if ("DELETED".equals(analysis.status)) {
            throw new ResponseStatusException(HttpStatus.GONE, "This video is in the recycle bin");
        }
        if (analysis.annotatedObjectKey == null || analysis.annotatedObjectKey.isBlank()) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Annotated video is not available yet");
        }
        String url = storage.presignGet(analysis.annotatedObjectKey, GET_LIFETIME);
        return ResponseEntity.ok(Map.of("videoUrl", url, "expiresAt", Instant.now().plus(GET_LIFETIME)));
    }

    @GetMapping("/{id}/crops/{filename}")
    public ResponseEntity<?> getFishCropUrl(
            @PathVariable UUID id,
            @PathVariable String filename,
            Authentication authentication) {
        CurrentUser current = currentUser(authentication);
        Analysis analysis = analyses.findByIdAndUserId(id, current.id())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Analysis not found"));
        if ("DELETED".equals(analysis.status)) {
            throw new ResponseStatusException(HttpStatus.GONE, "This video is in the recycle bin");
        }
        if (!filename.matches("[A-Za-z0-9_.-]{1,100}") || filename.equals(".") || filename.equals("..")) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid crop filename");
        }
        String objectKey = "analyses/" + id + "/crops/" + filename;
        String url = storage.presignGet(objectKey, GET_LIFETIME);
        return ResponseEntity.ok(Map.of("imageUrl", url, "expiresAt", Instant.now().plus(GET_LIFETIME)));
    }

    @GetMapping("/{id}/video-url")
    public ResponseEntity<?> getVideoUrl(@PathVariable UUID id, Authentication authentication) {
        CurrentUser current = currentUser(authentication);
        Analysis analysis = analyses.findByIdAndUserId(id, current.id())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Analysis not found"));
        if ("DELETED".equals(analysis.status)) {
            throw new ResponseStatusException(HttpStatus.GONE, "This video is in the recycle bin");
        }
        if (!storage.isEnabled()) {
            return ResponseEntity.ok(Map.of("videoUrl", "/api/analyses/" + id + "/video"));
        }
        String url = storage.presignGet(analysis.storedFilename, GET_LIFETIME);
        return ResponseEntity.ok(Map.of(
                "videoUrl", url,
                "expiresAt", Instant.now().plus(GET_LIFETIME)
        ));
    }

    private void failUploadAndDeleteObject(Analysis analysis, String message) {
        boolean objectDeleted = false;
        try {
            storage.delete(analysis.storedFilename);
            objectDeleted = true;
        } catch (Exception exception) {
            // Preserve the reserved bytes if R2 deletion failed; the daemon cleanup retries expired intents.
            log.warn("Could not remove rejected R2 upload {}", analysis.id, exception);
        }

        analysis.status = "FAILED";
        analysis.errorMessage = message;
        analysis.updatedAt = Instant.now();
        if (objectDeleted) {
            analysis.fileSizeBytes = 0;
            analysis.uploadExpiresAt = null;
        } else {
            // Make the daemon's expired-intent cleanup eligible immediately.
            analysis.uploadExpiresAt = Instant.now().minusSeconds(1);
        }
        analyses.save(analysis);
    }

    private void deleteTemporaryFile(Path file) {
        if (file == null) return;
        try {
            Files.deleteIfExists(file);
        } catch (IOException exception) {
            log.warn("Could not delete temporary upload validation file", exception);
        }
    }

    private CurrentUser currentUser(Authentication authentication) {
        if (authentication == null || !(authentication.getPrincipal() instanceof CurrentUser current)) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
        }
        return current;
    }

    private String safeFilename(String raw) {
        String value = raw.replace('\\', '/');
        value = value.substring(value.lastIndexOf('/') + 1).trim();
        if (value.isBlank() || value.length() > 255 || value.equals(".") || value.equals("..")) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid video filename");
        }
        return value;
    }

    private String extensionOf(String filename) {
        int dot = filename.lastIndexOf('.');
        if (dot < 1 || dot == filename.length() - 1) return "";
        return filename.substring(dot + 1).toLowerCase(Locale.ROOT);
    }

    private String expectedContentType(String extension) {
        return switch (extension) {
            case "mp4" -> "video/mp4";
            case "mov" -> "video/quicktime";
            case "webm" -> "video/webm";
            default -> null;
        };
    }

}
