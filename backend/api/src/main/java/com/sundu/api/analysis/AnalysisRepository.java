package com.sundu.api.analysis;
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.*;
public interface AnalysisRepository extends JpaRepository<Analysis,UUID>{List<Analysis> findAllByUserIdOrderByCreatedAtDesc(UUID userId);Optional<Analysis> findByIdAndUserId(UUID id,UUID userId);}
