package com.sundu.api.events;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

@Entity
@Table(name = "tracks")
public class Track {
    @Id
    public UUID id;

    @Column(name = "analysis_id", nullable = false)
    public UUID analysisId;

    @Column(name = "fish_id")
    public UUID fishId;

    @Column(name = "track_label", nullable = false, length = 80)
    public String trackLabel;

    @Column(name = "start_seconds", nullable = false, precision = 9, scale = 3)
    public BigDecimal startSeconds;

    @Column(name = "end_seconds", nullable = false, precision = 9, scale = 3)
    public BigDecimal endSeconds;

    @Column(name = "mean_speed_ratio", precision = 10, scale = 5)
    public BigDecimal meanSpeedRatio;

    @Column(name = "direction_changes_per_sec", precision = 10, scale = 5)
    public BigDecimal directionChangesPerSecond;

    @Column(name = "isolation_seconds", precision = 9, scale = 3)
    public BigDecimal isolationSeconds;

    @Column(name = "surface_time_pct", precision = 6, scale = 2)
    public BigDecimal surfaceTimePercent;

    @Column(name = "bottom_time_pct", precision = 6, scale = 2)
    public BigDecimal bottomTimePercent;

    @Column(name = "created_at", nullable = false)
    public Instant createdAt;

    protected Track() {}
}
