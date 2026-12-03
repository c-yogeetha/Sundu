package com.sundu.api.events;

import org.springframework.data.jpa.repository.JpaRepository;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

public interface StressEventRepository extends JpaRepository<StressEvent, UUID> {
    List<StressEvent> findTop250ByUserIdOrderByCreatedAtDesc(UUID userId);
    Optional<StressEvent> findByIdAndUserId(UUID id, UUID userId);
}
