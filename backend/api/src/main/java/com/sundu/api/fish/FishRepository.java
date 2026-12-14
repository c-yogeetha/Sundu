package com.sundu.api.fish;

import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.Optional;
import java.util.UUID;

public interface FishRepository extends JpaRepository<Fish, UUID> {
    List<Fish> findAllByTankIdAndUserIdAndActiveTrueOrderByCreatedAtAsc(UUID tankId, UUID userId);

    Optional<Fish> findByIdAndUserId(UUID id, UUID userId);

    boolean existsByTankIdAndNameIgnoreCaseAndActiveTrue(UUID tankId, String name);

    boolean existsByTankIdAndNameIgnoreCaseAndActiveTrueAndIdNot(UUID tankId, String name, UUID id);

    long countByTankIdAndUserIdAndActiveTrue(UUID tankId, UUID userId);
}
