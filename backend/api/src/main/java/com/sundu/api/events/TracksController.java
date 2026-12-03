package com.sundu.api.events;

import com.sundu.api.analysis.AnalysisRepository;
import com.sundu.api.auth.CurrentUser;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

import java.math.BigDecimal;
import java.util.List;
import java.util.UUID;

@RestController
@RequestMapping("/api/analyses/{analysisId}/tracks")
public class TracksController {
    public record TrackResponse(
            UUID id,
            UUID fishId,
            String trackLabel,
            BigDecimal startSeconds,
            BigDecimal endSeconds,
            BigDecimal meanSpeedRatio,
            BigDecimal directionChangesPerSecond,
            BigDecimal isolationSeconds,
            BigDecimal surfaceTimePercent,
            BigDecimal bottomTimePercent
    ) {}

    private final AnalysisRepository analyses;
    private final TrackRepository tracks;

    public TracksController(AnalysisRepository analyses, TrackRepository tracks) {
        this.analyses = analyses;
        this.tracks = tracks;
    }

    @GetMapping
    public List<TrackResponse> list(
            @PathVariable UUID analysisId,
            Authentication authentication
    ) {
        CurrentUser user = currentUser(authentication);
        analyses.findByIdAndUserId(analysisId, user.id())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Analysis not found"));

        return tracks.findAllByAnalysisIdOrderByStartSecondsAsc(analysisId)
                .stream().map(TracksController::view).toList();
    }

    private static CurrentUser currentUser(Authentication authentication) {
        if (authentication == null || !(authentication.getPrincipal() instanceof CurrentUser user)) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
        }
        return user;
    }

    private static TrackResponse view(Track track) {
        return new TrackResponse(
                track.id, track.fishId, track.trackLabel, track.startSeconds, track.endSeconds,
                track.meanSpeedRatio, track.directionChangesPerSecond, track.isolationSeconds,
                track.surfaceTimePercent, track.bottomTimePercent
        );
    }
}
