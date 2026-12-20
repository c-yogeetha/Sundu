package com.sundu.api.analysis;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.sundu.api.auth.CurrentUser;
import com.sundu.api.auth.User;
import com.sundu.api.auth.UserRepository;
import com.sundu.api.media.VideoProbeService;
import com.sundu.api.storage.StorageController;
import com.sundu.api.tank.Tank;
import com.sundu.api.tank.TankRepository;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.web.server.ResponseStatusException;

import java.io.IOException;
import java.math.BigDecimal;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class AnalysisControllerTest {
    private final AnalysisRepository analyses = mock(AnalysisRepository.class);
    private final TankRepository tanks = mock(TankRepository.class);
    private final UserRepository users = mock(UserRepository.class);
    private final VideoProbeService videoProbe = mock(VideoProbeService.class);

    private User owner;
    private Tank tank;
    private Analysis analysis;
    private UsernamePasswordAuthenticationToken authentication;

    @BeforeEach
    void setUp() {
        owner = new User("Sundu Test", "sundu-test@example.com", "hash");
        tank = new Tank(owner, "Main tank", 2, new BigDecimal("40"), new BigDecimal("25"));
        analysis = new Analysis(owner, tank, "sundu.mp4", "sundu.mp4", "side", "Sundu", true,
                new BigDecimal("2.0"), 2048, "DONE");
        // JPA hydrates this read-only scalar from analyses.tank_id when the entity is loaded.
        analysis.tankId = tank.id;
        authentication = new UsernamePasswordAuthenticationToken(
                new CurrentUser(owner.id, owner.name, owner.email), null, List.of()
        );
    }

    @Test
    void analysisAndStorageListsExposeThePersistedTankIdWithoutDereferencingLazyRelation() {
        when(analyses.findAllByUserIdAndStatusNotOrderByCreatedAtDesc(owner.id, "DELETED"))
                .thenReturn(List.of(analysis));
        when(analyses.findAllByUserIdOrderByCreatedAtDesc(owner.id)).thenReturn(List.of(analysis));

        AnalysisController api = controller(Path.of("/tmp/sundu-test-storage"));
        @SuppressWarnings("unchecked")
        List<Map<String, Object>> analysisItems = (List<Map<String, Object>>) api.list(authentication).getBody();
        StorageController storage = new StorageController(analyses, 524_288_000L);

        assertNotNull(analysisItems);
        assertEquals(tank.id, analysisItems.get(0).get("tankId"));
        assertEquals(tank.id, storage.overview(authentication).videos().get(0).tankId());
    }

    @Test
    void localVideoIsServedFromTheStorageRootAndRemainsOwnerScoped(@TempDir Path storageRoot) throws Exception {
        byte[] videoBytes = new byte[]{0, 0, 0, 24, 102, 116, 121, 112, 109, 112, 52, 50};
        Files.write(storageRoot.resolve("sundu.mp4"), videoBytes);
        when(analyses.findByIdAndUserId(analysis.id, owner.id)).thenReturn(Optional.of(analysis));

        var response = controller(storageRoot).localVideo(analysis.id, authentication);

        assertEquals(HttpStatus.OK, response.getStatusCode());
        assertEquals(MediaType.parseMediaType("video/mp4"), response.getHeaders().getContentType());
        assertEquals(videoBytes.length, response.getHeaders().getContentLength());
        assertNotNull(response.getBody());
        assertArrayEquals(videoBytes, Files.readAllBytes(response.getBody().getFile().toPath()));

        when(analyses.findByIdAndUserId(analysis.id, owner.id)).thenReturn(Optional.empty());
        ResponseStatusException error = assertThrows(ResponseStatusException.class,
                () -> controller(storageRoot).localVideo(analysis.id, authentication));
        assertEquals(HttpStatus.NOT_FOUND, error.getStatusCode());
    }


    @Test
    void rejectsEmptyAndUnsupportedLocalUploadsBeforeTouchingStorage() {
        AnalysisController api = controller(Path.of("/tmp/sundu-test-storage"));
        MockMultipartFile empty = new MockMultipartFile("file", "empty.mp4", "video/mp4", new byte[0]);
        MockMultipartFile unsupported = new MockMultipartFile("file", "clip.avi", "video/x-msvideo", new byte[]{1, 2, 3});

        ResponseStatusException emptyError = assertThrows(ResponseStatusException.class,
                () -> api.upload(empty, tank.id.toString(), "side", null, null, authentication));
        ResponseStatusException formatError = assertThrows(ResponseStatusException.class,
                () -> api.upload(unsupported, tank.id.toString(), "side", null, null, authentication));

        assertEquals(HttpStatus.BAD_REQUEST, emptyError.getStatusCode());
        assertEquals(HttpStatus.BAD_REQUEST, formatError.getStatusCode());
        verifyNoInteractions(tanks, users, analyses, videoProbe);
    }

    @Test
    void rejectsInvalidViewAndForeignTankBeforeWritingVideo(@TempDir Path storageRoot) throws Exception {
        AnalysisController api = controller(storageRoot);
        MockMultipartFile video = new MockMultipartFile("file", "clip.mp4", "video/mp4", new byte[]{1, 2, 3});

        ResponseStatusException viewError = assertThrows(ResponseStatusException.class,
                () -> api.upload(video, tank.id.toString(), "front", null, null, authentication));
        assertEquals(HttpStatus.BAD_REQUEST, viewError.getStatusCode());

        when(tanks.findByIdAndUserId(tank.id, owner.id)).thenReturn(Optional.empty());
        ResponseStatusException tankError = assertThrows(ResponseStatusException.class,
                () -> api.upload(video, tank.id.toString(), "side", null, null, authentication));
        assertEquals(HttpStatus.NOT_FOUND, tankError.getStatusCode());
        assertEquals(0, Files.list(storageRoot).count());
        verifyNoInteractions(videoProbe);
    }

    @Test
    void removesLocalVideoWhenMediaProbeFails(@TempDir Path storageRoot) throws Exception {
        when(tanks.findByIdAndUserId(tank.id, owner.id)).thenReturn(Optional.of(tank));
        when(analyses.sumFileSizeBytesByUserId(owner.id)).thenReturn(0L);
        when(videoProbe.probeDuration(any(Path.class))).thenThrow(new IOException("Invalid video"));
        MockMultipartFile video = new MockMultipartFile("file", "invalid.mp4", "video/mp4", new byte[]{1, 2, 3});

        ResponseStatusException error = assertThrows(ResponseStatusException.class,
                () -> controller(storageRoot).upload(video, tank.id.toString(), "side", null, null, authentication));

        assertEquals(HttpStatus.BAD_REQUEST, error.getStatusCode());
        try (var files = Files.list(storageRoot)) {
            assertEquals(0, files.count(), "a rejected upload must not leave an orphan file");
        }
        verify(analyses, never()).save(any(Analysis.class));
    }

    @Test
    void removesLocalVideoWhenDurationExceedsSixtySeconds(@TempDir Path storageRoot) throws Exception {
        when(tanks.findByIdAndUserId(tank.id, owner.id)).thenReturn(Optional.of(tank));
        when(analyses.sumFileSizeBytesByUserId(owner.id)).thenReturn(0L);
        when(videoProbe.probeDuration(any(Path.class))).thenReturn(new BigDecimal("60.01"));
        MockMultipartFile video = new MockMultipartFile("file", "long.mp4", "video/mp4", new byte[]{1, 2, 3});

        ResponseStatusException error = assertThrows(ResponseStatusException.class,
                () -> controller(storageRoot).upload(video, tank.id.toString(), "side", null, null, authentication));

        assertEquals(HttpStatus.BAD_REQUEST, error.getStatusCode());
        try (var files = Files.list(storageRoot)) {
            assertEquals(0, files.count(), "an over-duration upload must not leave an orphan file");
        }
        verify(analyses, never()).save(any(Analysis.class));
    }

    @Test
    void localVideoRejectsDeletedAndPathTraversalRecords(@TempDir Path storageRoot) {
        when(analyses.findByIdAndUserId(analysis.id, owner.id)).thenReturn(Optional.of(analysis));
        AnalysisController api = controller(storageRoot);

        analysis.status = "DELETED";
        ResponseStatusException deletedError = assertThrows(ResponseStatusException.class,
                () -> api.localVideo(analysis.id, authentication));
        assertEquals(HttpStatus.GONE, deletedError.getStatusCode());

        analysis.status = "DONE";
        analysis.storedFilename = "../outside.mp4";
        ResponseStatusException pathError = assertThrows(ResponseStatusException.class,
                () -> api.localVideo(analysis.id, authentication));
        assertEquals(HttpStatus.NOT_FOUND, pathError.getStatusCode());
    }


    @Test
    void rejectsFishNameLongerThanTheDatabaseColumnBeforeWritingVideo(@TempDir Path storageRoot) throws Exception {
        AnalysisController api = controller(storageRoot);
        MockMultipartFile video = new MockMultipartFile("file", "clip.mp4", "video/mp4", new byte[]{1, 2, 3});

        ResponseStatusException error = assertThrows(ResponseStatusException.class,
                () -> api.upload(video, tank.id.toString(), "side", "F".repeat(81), "false", authentication));

        assertEquals(HttpStatus.BAD_REQUEST, error.getStatusCode());
        try (var files = Files.list(storageRoot)) {
            assertEquals(0, files.count());
        }
        verifyNoInteractions(tanks, users, analyses, videoProbe);
    }

    @Test
    void rejectsMalformedSeenBeforeValueInsteadOfSilentlyTreatingItAsFalse(@TempDir Path storageRoot) throws Exception {
        AnalysisController api = controller(storageRoot);
        MockMultipartFile video = new MockMultipartFile("file", "clip.mp4", "video/mp4", new byte[]{1, 2, 3});

        ResponseStatusException error = assertThrows(ResponseStatusException.class,
                () -> api.upload(video, tank.id.toString(), "side", null, "sometimes", authentication));

        assertEquals(HttpStatus.BAD_REQUEST, error.getStatusCode());
        try (var files = Files.list(storageRoot)) {
            assertEquals(0, files.count());
        }
        verifyNoInteractions(tanks, users, analyses, videoProbe);
    }

    @Test
    void sanitizesOriginalClientFilenameBeforePersistingIt(@TempDir Path storageRoot) throws Exception {
        when(tanks.findByIdAndUserId(tank.id, owner.id)).thenReturn(Optional.of(tank));
        when(analyses.sumFileSizeBytesByUserId(owner.id)).thenReturn(0L);
        when(users.findById(owner.id)).thenReturn(Optional.of(owner));
        when(videoProbe.probeDuration(any(Path.class))).thenReturn(new BigDecimal("2.0"));
        when(analyses.save(any(Analysis.class))).thenAnswer(invocation -> invocation.getArgument(0));
        MockMultipartFile video = new MockMultipartFile("file", "..\\\\private-name.mp4", "video/mp4", new byte[]{1, 2, 3});

        controller(storageRoot).upload(video, tank.id.toString(), "side", "  Sundu  ", "true", authentication);

        var captor = org.mockito.ArgumentCaptor.forClass(Analysis.class);
        verify(analyses, atLeastOnce()).save(captor.capture());
        assertEquals("private-name.mp4", captor.getAllValues().get(0).originalFilename);
        assertEquals("Sundu", captor.getAllValues().get(0).fishName);
        assertTrue(captor.getAllValues().get(0).seenBefore);
    }

    @Test
    void removesStoredVideoWhenAnalysisPersistenceFails(@TempDir Path storageRoot) throws Exception {
        when(tanks.findByIdAndUserId(tank.id, owner.id)).thenReturn(Optional.of(tank));
        when(analyses.sumFileSizeBytesByUserId(owner.id)).thenReturn(0L);
        when(users.findById(owner.id)).thenReturn(Optional.of(owner));
        when(videoProbe.probeDuration(any(Path.class))).thenReturn(new BigDecimal("2.0"));
        when(analyses.save(any(Analysis.class))).thenThrow(new IllegalStateException("database unavailable"));
        MockMultipartFile video = new MockMultipartFile("file", "clip.mp4", "video/mp4", new byte[]{1, 2, 3});

        assertThrows(IllegalStateException.class,
                () -> controller(storageRoot).upload(video, tank.id.toString(), "side", null, null, authentication));

        try (var files = Files.list(storageRoot)) {
            assertEquals(0, files.count(), "database persistence failure must not orphan a local video");
        }
    }


    @Test
    void rejectsUploadWhenAccountQuotaIsAlreadyExhausted(@TempDir Path storageRoot) throws Exception {
        when(tanks.findByIdAndUserId(tank.id, owner.id)).thenReturn(Optional.of(tank));
        when(analyses.sumFileSizeBytesByUserId(owner.id)).thenReturn(524_288_000L);
        MockMultipartFile video = new MockMultipartFile("file", "clip.mp4", "video/mp4", new byte[]{1, 2, 3});

        ResponseStatusException error = assertThrows(ResponseStatusException.class,
                () -> controller(storageRoot).upload(video, tank.id.toString(), "side", null, null, authentication));

        assertEquals(HttpStatus.INSUFFICIENT_STORAGE, error.getStatusCode());
        try (var files = Files.list(storageRoot)) {
            assertEquals(0, files.count());
        }
        verify(analyses, never()).save(any(Analysis.class));
        verifyNoInteractions(videoProbe, users);
    }

    @Test
    void localMultipartRouteEnforcesFiveUploadsPerTenMinutes(@TempDir Path storageRoot) throws Exception {
        when(tanks.findByIdAndUserId(tank.id, owner.id)).thenReturn(Optional.of(tank));
        when(analyses.sumFileSizeBytesByUserId(owner.id)).thenReturn(0L);
        when(users.findById(owner.id)).thenReturn(Optional.of(owner));
        when(videoProbe.probeDuration(any(Path.class))).thenReturn(new BigDecimal("2.0"));
        when(analyses.save(any(Analysis.class))).thenAnswer(invocation -> invocation.getArgument(0));
        AnalysisController api = controller(storageRoot);

        for (int index = 0; index < 5; index++) {
            MockMultipartFile video = new MockMultipartFile(
                    "file", "clip-" + index + ".mp4", "video/mp4", new byte[]{1, 2, 3}
            );
            var response = api.upload(video, tank.id.toString(), "side", null, null, authentication);
            assertEquals(HttpStatus.ACCEPTED, response.getStatusCode());
        }

        MockMultipartFile sixth = new MockMultipartFile("file", "clip-6.mp4", "video/mp4", new byte[]{1, 2, 3});
        ResponseStatusException error = assertThrows(ResponseStatusException.class,
                () -> api.upload(sixth, tank.id.toString(), "side", null, null, authentication));

        assertEquals(HttpStatus.TOO_MANY_REQUESTS, error.getStatusCode());
        try (var files = Files.list(storageRoot)) {
            assertEquals(5, files.count());
        }
    }

    @Test
    void legacyHttpWorkerRequiresAnInternalServiceToken() {
        assertThrows(IllegalStateException.class, () -> new AnalysisController(
                analyses, tanks, users, new ObjectMapper(), videoProbe,
                "/tmp/sundu-test-storage", 524_288_000L,
                "http://localhost:8001", "http", "local", ""
        ));
    }

    private AnalysisController controller(Path storageRoot) {
        return new AnalysisController(analyses, tanks, users, new ObjectMapper(), videoProbe,
                storageRoot.toString(), 524_288_000L, "http://localhost:8001", "http", "local", "test-worker-token");
    }
}
