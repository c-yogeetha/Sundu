package com.sundu.api.events;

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

class EventsControllerTest {
    private final StressEventRepository events = mock(StressEventRepository.class);
    private final UUID userId = UUID.randomUUID();
    private final UsernamePasswordAuthenticationToken authentication =
            new UsernamePasswordAuthenticationToken(new CurrentUser(userId, "Keeper", "keeper@example.test"), null, List.of());

    @Test
    void listQueriesOnlyEventsOwnedByTheAuthenticatedUser() {
        when(events.findTop250ByUserIdOrderByCreatedAtDesc(userId)).thenReturn(List.of());

        assertTrue(new EventsController(events).list(null, null, null, authentication).isEmpty());

        verify(events).findTop250ByUserIdOrderByCreatedAtDesc(userId);
    }

    @Test
    void cannotResolveAnotherUsersEvent() {
        UUID eventId = UUID.randomUUID();
        when(events.findByIdAndUserId(eventId, userId)).thenReturn(Optional.empty());

        ResponseStatusException error = assertThrows(ResponseStatusException.class,
                () -> new EventsController(events).resolve(eventId, authentication));

        assertEquals(HttpStatus.NOT_FOUND, error.getStatusCode());
        verify(events, never()).save(any(StressEvent.class));
    }
}
