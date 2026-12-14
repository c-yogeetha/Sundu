package com.sundu.api.events;

import com.sundu.api.analysis.AnalysisRepository;
import com.sundu.api.auth.CurrentUser;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.web.server.ResponseStatusException;

import java.util.List;
import java.util.Optional;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class TracksControllerTest {
    private final AnalysisRepository analyses = mock(AnalysisRepository.class);
    private final TrackRepository tracks = mock(TrackRepository.class);
    private final UUID userId = UUID.randomUUID();
    private final UsernamePasswordAuthenticationToken authentication =
            new UsernamePasswordAuthenticationToken(new CurrentUser(userId, "Keeper", "keeper@example.test"), null, List.of());

    @Test
    void trackQueryDoesNotRunWhenAnalysisBelongsToAnotherUser() {
        UUID analysisId = UUID.randomUUID();
        when(analyses.findByIdAndUserId(analysisId, userId)).thenReturn(Optional.empty());

        ResponseStatusException error = assertThrows(ResponseStatusException.class,
                () -> new TracksController(analyses, tracks).list(analysisId, authentication));

        assertEquals(HttpStatus.NOT_FOUND, error.getStatusCode());
        verifyNoInteractions(tracks);
    }
}
