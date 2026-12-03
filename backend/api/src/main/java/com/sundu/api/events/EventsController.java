package com.sundu.api.events;

import com.sundu.api.auth.CurrentUser;
import jakarta.validation.constraints.NotNull;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.UUID;

@RestController
@RequestMapping("/api/events")
public class EventsController {
    public record EventResponse(
            UUID id,
            UUID tankId,
            UUID analysisId,
            UUID trackId,
            String trackLabel,
            BigDecimal startSeconds,
            BigDecimal endSeconds,
            String behaviour,
            String possibleCause,
            String suggestion,
            String severity,
            boolean resolved,
            Instant resolvedAt,
            Instant createdAt
    ) {}

    private final StressEventRepository events;

    public EventsController(StressEventRepository events) {
        this.events = events;
    }

    @GetMapping
    public List<EventResponse> list(
            @RequestParam(required = false) UUID tankId,
            @RequestParam(required = false) UUID analysisId,
            @RequestParam(required = false) Boolean resolved,
            Authentication authentication
    ) {
        CurrentUser user = currentUser(authentication);
        return events.findTop250ByUserIdOrderByCreatedAtDesc(user.id()).stream()
                .filter(event -> tankId == null || tankId.equals(event.tankId))
                .filter(event -> analysisId == null || analysisId.equals(event.analysisId))
                .filter(event -> resolved == null || resolved == event.resolved)
                .map(EventsController::view)
                .toList();
    }

    @PatchMapping("/{eventId}/resolve")
    @Transactional
    public EventResponse resolve(@PathVariable UUID eventId, Authentication authentication) {
        CurrentUser user = currentUser(authentication);
        StressEvent event = events.findByIdAndUserId(eventId, user.id())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Event not found"));
        if (!event.resolved) {
            event.resolved = true;
            event.resolvedAt = Instant.now();
        }
        return view(event);
    }

    private static CurrentUser currentUser(Authentication authentication) {
        if (authentication == null || !(authentication.getPrincipal() instanceof CurrentUser user)) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
        }
        return user;
    }

    private static EventResponse view(StressEvent event) {
        return new EventResponse(
                event.id, event.tankId, event.analysisId, event.trackId, event.trackLabel,
                event.startSeconds, event.endSeconds, event.behaviour, event.possibleCause,
                event.suggestion, event.severity, event.resolved, event.resolvedAt, event.createdAt
        );
    }
}
