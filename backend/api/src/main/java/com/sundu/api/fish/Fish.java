package com.sundu.api.fish;

import jakarta.persistence.*;
import java.time.Instant;
import java.util.UUID;

@Entity
@Table(name = "fish")
public class Fish {
    @Id
    public UUID id;

    @Column(name = "user_id", nullable = false)
    public UUID userId;

    @Column(name = "tank_id", nullable = false)
    public UUID tankId;

    @Column(nullable = false, length = 80)
    public String name;

    @Column(columnDefinition = "text")
    public String notes;

    @Column(nullable = false)
    public boolean active;

    @Column(name = "created_at", nullable = false)
    public Instant createdAt;

    @Column(name = "updated_at", nullable = false)
    public Instant updatedAt;

    protected Fish() {}

    public Fish(UUID userId, UUID tankId, String name) {
        this.id = UUID.randomUUID();
        this.userId = userId;
        this.tankId = tankId;
        this.name = name;
        this.active = true;
        this.createdAt = Instant.now();
        this.updatedAt = this.createdAt;
    }
}
