package com.sundu.api.events;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

@Entity
@Table(name = "stress_events")
public class StressEvent {
    @Id
    public UUID id;

    @Column(name = "user_id", nullable = false)
    public UUID userId;

    @Column(name = "tank_id", nullable = false)
    public UUID tankId;

    @Column(name = "analysis_id", nullable = false)
    public UUID analysisId;

    @Column(name = "track_id")
    public UUID trackId;

    @Column(name = "track_label", length = 80)
    public String trackLabel;

    @Column(name = "start_seconds", nullable = false, precision = 9, scale = 3)
    public BigDecimal startSeconds;

    @Column(name = "end_seconds", nullable = false, precision = 9, scale = 3)
    public BigDecimal endSeconds;

    @Column(nullable = false, length = 160)
    public String behaviour;

    @Column(name = "possible_cause", length = 255)
    public String possibleCause;

    @Column(columnDefinition = "text")
    public String suggestion;

    @Column(nullable = false, length = 16)
    public String severity;

    @Column(nullable = false)
    public boolean resolved;

    @Column(name = "resolved_at")
    public Instant resolvedAt;

    @Column(name = "created_at", nullable = false)
    public Instant createdAt;

    protected StressEvent() {}
}
