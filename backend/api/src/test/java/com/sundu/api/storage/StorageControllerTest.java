package com.sundu.api.storage;

import com.sundu.api.analysis.Analysis;
import com.sundu.api.analysis.AnalysisRepository;
import com.sundu.api.auth.CurrentUser;
import com.sundu.api.auth.User;
import com.sundu.api.tank.Tank;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.web.server.ResponseStatusException;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.*;

class StorageControllerTest {
    private final AnalysisRepository analyses = mock(AnalysisRepository.class);
    private final R2ObjectStorage storage = mock(R2ObjectStorage.class);

    private final User owner = new User("Fishkeeper", "fishkeeper@example.com", "hash");
    private final Tank tank = new Tank(owner, "Main tank", 2, new BigDecimal("80"), new BigDecimal("25"));
    private final CurrentUser principal = new CurrentUser(owner.id, owner.name, owner.email);
    private final UsernamePasswordAuthenticationToken authentication =
            new UsernamePasswordAuthenticationToken(principal, null, List.of());

    private Analysis analysis;

    @BeforeEach
    void setUp() {
        analysis = new Analysis(owner, tank, "clip.mp4", "analyses/clip.mp4", "side",
                null, false, new BigDecimal("20"), 400_000, "DONE");
        when(analyses.findByIdAndUserIdForUpdate(any(UUID.class), eq(owner.id)))
                .thenReturn(Optional.of(analysis));
    }

    @Test
    void deleteMovesVideoToRecycleBinForSevenDaysWithoutDeletingMedia() {
        StorageController controller = new StorageController(analyses, 500_000_000);

        var response = controller.moveToRecycleBin(analysis.id, authentication);

        assertEquals("DELETED", response.status());
        assertEquals("DONE", analysis.deletedFromStatus);
        assertNotNull(analysis.deletedAt);
        assertNotNull(analysis.purgeAt);
        assertTrue(analysis.purgeAt.isAfter(Instant.now().plusSeconds(6L * 24 * 60 * 60)));
        verify(storage, never()).delete(anyString());
    }

    @Test
    void restoreReturnsQueuedJobsToTheQueueAndClearsRecycleTimestamps() {
        analysis.status = "DELETED";
        analysis.deletedFromStatus = "RUNNING";
        analysis.deletedAt = Instant.now().minusSeconds(60);
        analysis.purgeAt = Instant.now().plusSeconds(3600);

        StorageController controller = new StorageController(analyses, 500_000_000);
        var response = controller.restore(analysis.id, authentication);

        assertEquals("QUEUED", response.status());
        assertEquals(0, analysis.progress);
        assertNull(analysis.deletedAt);
        assertNull(analysis.purgeAt);
        assertNull(analysis.deletedFromStatus);
    }

    @Test
    void restoreRejectsItemsPastTheirPurgeTime() {
        analysis.status = "DELETED";
        analysis.deletedFromStatus = "DONE";
        analysis.deletedAt = Instant.now().minusSeconds(8L * 24 * 60 * 60);
        analysis.purgeAt = Instant.now().minusSeconds(1);

        ResponseStatusException error = assertThrows(ResponseStatusException.class,
                () -> new StorageController(analyses, 500_000_000)
                        .restore(analysis.id, authentication));

        assertEquals(HttpStatus.GONE, error.getStatusCode());
        assertEquals("DELETED", analysis.status);
    }

    @Test
    void anotherUsersVideoIsNotVisibleToDeleteOrRestore() {
        when(analyses.findByIdAndUserIdForUpdate(any(UUID.class), eq(owner.id)))
                .thenReturn(Optional.empty());

        ResponseStatusException error = assertThrows(ResponseStatusException.class,
                () -> new StorageController(analyses, 500_000_000)
                        .moveToRecycleBin(analysis.id, authentication));

        assertEquals(HttpStatus.NOT_FOUND, error.getStatusCode());
    }
}
