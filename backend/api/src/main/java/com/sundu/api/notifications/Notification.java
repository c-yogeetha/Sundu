package com.sundu.api.notifications;

import jakarta.persistence.*;
import java.time.Instant;
import java.util.UUID;

@Entity
@Table(name = "notifications")
public class Notification {
    @Id
    public UUID id;

    @Column(name = "user_id", nullable = false)
    public UUID userId;

    @Column(name = "analysis_id")
    public UUID analysisId;

    @Column(name = "event_id")
    public UUID eventId;

    @Column(name = "notification_type", nullable = false, length = 40)
    public String type;

    @Column(nullable = false, length = 160)
    public String title;

    @Column(nullable = false, columnDefinition = "text")
    public String message;

    @Column(name = "read_at")
    public Instant readAt;

    @Column(name = "created_at", nullable = false)
    public Instant createdAt;

    protected Notification() {}
}
