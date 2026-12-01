package com.sundu.api.tank;
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.*;
public interface TankRepository extends JpaRepository<Tank,UUID>{List<Tank> findAllByUserIdOrderByCreatedAtDesc(UUID userId);Optional<Tank> findByIdAndUserId(UUID id,UUID userId);}
