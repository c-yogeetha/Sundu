package com.sundu.api.tank;

import jakarta.persistence.LockModeType;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.List;
import java.util.Optional;
import java.util.UUID;

public interface TankRepository extends JpaRepository<Tank, UUID> {
    List<Tank> findAllByUserIdOrderByCreatedAtDesc(UUID userId);

    Optional<Tank> findByIdAndUserId(UUID id, UUID userId);

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select tank from Tank tank where tank.id = :id and tank.user.id = :userId")
    Optional<Tank> findByIdAndUserIdForUpdate(@Param("id") UUID id, @Param("userId") UUID userId);
}
