package com.sundu.api.analysis;

import com.sundu.api.auth.CurrentUser;
import com.sundu.api.auth.User;
import com.sundu.api.auth.UserRepository;
import com.sundu.api.media.VideoProbeService;
import com.sundu.api.storage.R2ObjectStorage;
import com.sundu.api.worker.EmbeddedWorkerProcess;
import com.sundu.api.tank.Tank;
import com.sundu.api.tank.TankRepository;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.http.HttpStatus;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.web.server.ResponseStatusException;

import java.math.BigDecimal;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.*;

class UploadIntentControllerTest {
    private final AnalysisRepository analyses = mock(AnalysisRepository.class);
    private final TankRepository tanks = mock(TankRepository.class);
    private final UserRepository users = mock(UserRepository.class);
    private final R2ObjectStorage storage = mock(R2ObjectStorage.class);
    private final VideoProbeService videoProbe = mock(VideoProbeService.class);
    @SuppressWarnings("unchecked")
    private final ObjectProvider<EmbeddedWorkerProcess> embeddedWorker = mock(ObjectProvider.class);

    private User owner;
    private Tank tank;
    private Analysis analysis;
    private CurrentUser principal;
    private UsernamePasswordAuthenticationToken authentication;

    @BeforeEach
    void setUp() {
        owner = new User("Fishkeeper", "fishkeeper@example.com", "hash");
        tank = new Tank(owner, "Main tank", 2, new BigDecimal("80.00"), new BigDecimal("25.0"));
        principal = new CurrentUser(owner.id, owner.name, owner.email);
        authentication = new UsernamePasswordAuthenticationToken(principal, null, List.of());
        analysis = new Analysis(owner, tank, "clip.mp4", "",
                "side", null, false, null, 400_000, "UPLOADING");
        analysis.storedFilename = "analyses/" + analysis.id + "/original.mp4";
        analysis.uploadExpiresAt = Instant.now().plusSeconds(300);
        when(analyses.findByIdAndUserIdForUpdate(any(UUID.class), eq(owner.id)))
                .thenReturn(Optional.of(analysis));
    }

    @Test
    void successfulCompletionVerifiesTheAlreadyFinalObjectWithoutWritingItAgain(@TempDir Path tempDir) throws Exception {
        String finalKey = analysis.storedFilename;
        Path temporaryFile = tempDir.resolve("upload.mp4");
        Files.write(temporaryFile, new byte[]{1, 2, 3});
        when(storage.sizeOf(finalKey)).thenReturn(analysis.fileSizeBytes);
        when(storage.downloadToTemp(finalKey)).thenReturn(temporaryFile);
        when(videoProbe.probeDuration(temporaryFile)).thenReturn(new BigDecimal("32.5"));

        UploadIntentController controller = controller();
        var response = controller.completeUpload(analysis.id, authentication);

        assertEquals(HttpStatus.ACCEPTED, response.getStatusCode());
        assertEquals("QUEUED", analysis.status);
        assertEquals(0, analysis.progress);
        assertEquals(new BigDecimal("32.5"), analysis.durationSeconds);
        assertNull(analysis.uploadExpiresAt);
        assertEquals(finalKey, analysis.storedFilename);
        verify(storage).sizeOf(finalKey);
        verify(storage).downloadToTemp(finalKey);
        verify(storage, never()).delete(finalKey);
        verify(analyses).findByIdAndUserIdForUpdate(analysis.id, owner.id);
        verify(analyses).save(analysis);
        assertFalse(Files.exists(temporaryFile));
    }

    @Test
    void uploadIntentSignsThePermanentAnalysisObjectKey() {
        when(storage.isEnabled()).thenReturn(true);
        when(tanks.findByIdAndUserId(tank.id, owner.id)).thenReturn(Optional.of(tank));
        when(users.findByIdForUpdate(owner.id)).thenReturn(Optional.of(owner));
        when(analyses.countByUserIdAndCreatedAtAfter(eq(owner.id), any(Instant.class))).thenReturn(0L);
        when(analyses.sumFileSizeBytesByUserId(owner.id)).thenReturn(0L);

        var request = new UploadIntentController.UploadIntentRequest(
                "clip.mp4", "video/mp4", 400_000, tank.id, "side", null, false);
        var response = controller().createUploadIntent(request, authentication);
        var body = (UploadIntentController.UploadIntentResponse) response.getBody();

        assertEquals(HttpStatus.CREATED, response.getStatusCode());
        assertNotNull(body);
        assertEquals("UPLOADING", body.status());
        assertEquals("analyses/" + body.analysisId() + "/original.mp4", body.objectKey());
        verify(storage).presignPut(body.objectKey(), "video/mp4", Duration.ofMinutes(15));
        verify(analyses).save(argThat(saved -> saved.storedFilename.equals(body.objectKey())));
    }

    @Test
    void expiredUploadIsFailedAndItsReservationReleasedWhenObjectDeletionSucceeds() {
        analysis.uploadExpiresAt = Instant.now().minusSeconds(1);

        ResponseStatusException error = assertThrows(ResponseStatusException.class,
                () -> controller().completeUpload(analysis.id, authentication));

        assertEquals(HttpStatus.GONE, error.getStatusCode());
        assertEquals("FAILED", analysis.status);
        assertEquals(0, analysis.fileSizeBytes);
        assertNull(analysis.uploadExpiresAt);
        verify(storage).delete(analysis.storedFilename);
        verify(analyses).save(analysis);
    }

    @Test
    void expiredUploadKeepsQuotaReservedUntilObjectCanBeDeleted() {
        analysis.uploadExpiresAt = Instant.now().minusSeconds(1);
        doThrow(new IllegalStateException("R2 unavailable")).when(storage).delete(analysis.storedFilename);

        ResponseStatusException error = assertThrows(ResponseStatusException.class,
                () -> controller().completeUpload(analysis.id, authentication));

        assertEquals(HttpStatus.GONE, error.getStatusCode());
        assertEquals("FAILED", analysis.status);
        assertEquals(400_000, analysis.fileSizeBytes);
        assertTrue(analysis.uploadExpiresAt.isBefore(Instant.now()));
        verify(analyses).save(analysis);
    }

    @Test
    void secondCompletionIsRejectedWithoutTouchingStorage() {
        analysis.status = "QUEUED";

        ResponseStatusException error = assertThrows(ResponseStatusException.class,
                () -> controller().completeUpload(analysis.id, authentication));

        assertEquals(HttpStatus.CONFLICT, error.getStatusCode());
        verifyNoInteractions(storage);
        verify(analyses, never()).save(any(Analysis.class));
    }

    private UploadIntentController controller() {
        when(embeddedWorker.getIfAvailable()).thenReturn(null);
        return new UploadIntentController(analyses, tanks, users, storage, videoProbe, embeddedWorker, 500_000_000);
    }
}
