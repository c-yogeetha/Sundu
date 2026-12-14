package com.sundu.api.tank;

import com.sundu.api.analysis.AnalysisRepository;
import com.sundu.api.auth.CurrentUser;
import com.sundu.api.auth.User;
import com.sundu.api.auth.UserRepository;
import com.sundu.api.fish.FishRepository;
import jakarta.validation.Valid;
import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

import java.math.BigDecimal;
import java.util.List;
import java.util.UUID;

@RestController
@RequestMapping("/api/tanks")
public class TankController {
    public record TankRequest(
            @NotBlank @Size(max = 100) String name,
            @Min(1) @Max(100) int fishCount,
            @DecimalMin("1.0") BigDecimal volume,
            @DecimalMin("0.0") @DecimalMax("40.0") BigDecimal temperature
    ) {}

    public record TankResponse(UUID id, String name, int fishCount, BigDecimal volume, BigDecimal temperature) {}

    private final TankRepository tanks;
    private final UserRepository users;
    private final FishRepository fish;
    private final AnalysisRepository analyses;

    public TankController(
            TankRepository tanks,
            UserRepository users,
            FishRepository fish,
            AnalysisRepository analyses
    ) {
        this.tanks = tanks;
        this.users = users;
        this.fish = fish;
        this.analyses = analyses;
    }

    @GetMapping
    public ResponseEntity<?> list(Authentication authentication) {
        CurrentUser user = currentUser(authentication);
        return ResponseEntity.ok(tanks.findAllByUserIdOrderByCreatedAtDesc(user.id())
                .stream().map(this::view).toList());
    }

    @PostMapping
    public ResponseEntity<?> create(@Valid @RequestBody TankRequest request, Authentication authentication) {
        CurrentUser current = currentUser(authentication);
        User owner = users.findById(current.id())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.UNAUTHORIZED));
        Tank tank = tanks.save(new Tank(
                owner,
                request.name().trim(),
                request.fishCount(),
                request.volume(),
                request.temperature()
        ));
        return ResponseEntity.status(HttpStatus.CREATED).body(view(tank));
    }

    @PutMapping("/{id}")
    @Transactional
    public ResponseEntity<?> update(
            @PathVariable UUID id,
            @Valid @RequestBody TankRequest request,
            Authentication authentication
    ) {
        CurrentUser user = currentUser(authentication);
        Tank tank = tanks.findByIdAndUserIdForUpdate(id, user.id())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Tank not found"));
        long activeFish = fish.countByTankIdAndUserIdAndActiveTrue(tank.id, user.id());
        if (request.fishCount() < activeFish) {
            throw new ResponseStatusException(
                    HttpStatus.CONFLICT,
                    "The fish count cannot be lower than the number of registered fish"
            );
        }

        tank.name = request.name().trim();
        tank.fishCount = request.fishCount();
        tank.waterVolumeLitres = request.volume();
        tank.temperatureC = request.temperature();
        return ResponseEntity.ok(view(tank));
    }

    @DeleteMapping("/{id}")
    @Transactional
    public ResponseEntity<?> delete(@PathVariable UUID id, Authentication authentication) {
        CurrentUser user = currentUser(authentication);
        Tank tank = owned(id, user.id());
        if (analyses.countByTankId(tank.id) > 0) {
            throw new ResponseStatusException(
                    HttpStatus.CONFLICT,
                    "This tank still has video records. Wait until its recycle-bin videos are permanently purged after seven days before deleting the tank."
            );
        }
        tanks.delete(tank);
        return ResponseEntity.noContent().build();
    }

    private Tank owned(UUID id, UUID userId) {
        return tanks.findByIdAndUserId(id, userId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Tank not found"));
    }

    private static CurrentUser currentUser(Authentication authentication) {
        if (authentication == null || !(authentication.getPrincipal() instanceof CurrentUser user)) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
        }
        return user;
    }

    private TankResponse view(Tank tank) {
        return new TankResponse(tank.id, tank.name, tank.fishCount, tank.waterVolumeLitres, tank.temperatureC);
    }
}
