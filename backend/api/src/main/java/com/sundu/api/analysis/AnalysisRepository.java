package com.sundu.api.analysis;

import jakarta.persistence.LockModeType;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

public interface AnalysisRepository extends JpaRepository<Analysis, UUID> {
    List<Analysis> findAllByUserIdOrderByCreatedAtDesc(UUID userId);

    List<Analysis> findAllByUserIdAndStatusNotOrderByCreatedAtDesc(UUID userId, String status);

    Optional<Analysis> findByIdAndUserId(UUID id, UUID userId);

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select analysis from Analysis analysis where analysis.id = :id and analysis.user.id = :userId")
    Optional<Analysis> findByIdAndUserIdForUpdate(@Param("id") UUID id, @Param("userId") UUID userId);

    long countByUserIdAndCreatedAtAfter(UUID userId, Instant after);

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    List<Analysis> findAllByStatusAndPurgeAtLessThanEqualOrderByPurgeAtAsc(String status, Instant now);

    @Query("select coalesce(sum(analysis.fileSizeBytes), 0) from Analysis analysis where analysis.user.id = :userId")
    long sumFileSizeBytesByUserId(@Param("userId") UUID userId);

    @Query("select count(analysis) from Analysis analysis where analysis.tank.id = :tankId")
    long countByTankId(@Param("tankId") UUID tankId);
}
