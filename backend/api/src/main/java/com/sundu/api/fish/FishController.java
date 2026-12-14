package com.sundu.api.fish;

import com.sundu.api.auth.CurrentUser;
import com.sundu.api.tank.Tank;
import com.sundu.api.tank.TankRepository;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

import java.time.Instant;
import java.util.List;
import java.util.UUID;

@RestController
@RequestMapping("/api")
public class FishController {
    public record FishRequest(@NotBlank @Size(max = 80) String name, @Size(max = 2000) String notes) {}
    public record FishResponse(UUID id, UUID tankId, String name, String notes, boolean active, Instant createdAt) {}

    private final FishRepository fish;
    private final TankRepository tanks;

    public FishController(FishRepository fish, TankRepository tanks) {
        this.fish = fish;
        this.tanks = tanks;
    }

    @GetMapping("/tanks/{tankId}/fish")
    public List<FishResponse> list(@PathVariable UUID tankId, Authentication authentication) {
        CurrentUser user = currentUser(authentication);
        requireTank(tankId, user.id());
        return fish.findAllByTankIdAndUserIdAndActiveTrueOrderByCreatedAtAsc(tankId, user.id())
                .stream().map(FishController::view).toList();
    }

    @PostMapping("/tanks/{tankId}/fish")
    @Transactional
    public ResponseEntity<?> create(
            @PathVariable UUID tankId,
            @Valid @RequestBody FishRequest request,
            Authentication authentication
    ) {
        CurrentUser user = currentUser(authentication);
        Tank tank = tanks.findByIdAndUserIdForUpdate(tankId, user.id())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Tank not found"));
        String name = request.name().trim();

        if (fish.existsByTankIdAndNameIgnoreCaseAndActiveTrue(tankId, name)) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "A fish with this name already exists in the tank");
        }
        if (fish.countByTankIdAndUserIdAndActiveTrue(tankId, user.id()) >= tank.fishCount) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "The tank already has all of its fish records");
        }

        Fish created = new Fish(user.id(), tankId, name);
        created.notes = request.notes() == null ? null : request.notes().trim();
        created = fish.save(created);
        return ResponseEntity.status(HttpStatus.CREATED).body(view(created));
    }

    @PatchMapping("/fish/{fishId}")
    @Transactional
    public FishResponse rename(
            @PathVariable UUID fishId,
            @Valid @RequestBody FishRequest request,
            Authentication authentication
    ) {
        CurrentUser user = currentUser(authentication);
        Fish record = fish.findByIdAndUserId(fishId, user.id())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Fish not found"));
        if (!record.active) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Fish not found");
        }
        tanks.findByIdAndUserIdForUpdate(record.tankId, user.id())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Tank not found"));
        String name = request.name().trim();

        if (!record.name.equalsIgnoreCase(name)
                && fish.existsByTankIdAndNameIgnoreCaseAndActiveTrueAndIdNot(record.tankId, name, record.id)) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "A fish with this name already exists in the tank");
        }

        record.name = name;
        record.notes = request.notes() == null ? null : request.notes().trim();
        record.updatedAt = Instant.now();
        return view(record);
    }

    @DeleteMapping("/fish/{fishId}")
    @Transactional
    public ResponseEntity<Void> archive(@PathVariable UUID fishId, Authentication authentication) {
        CurrentUser user = currentUser(authentication);
        Fish record = fish.findByIdAndUserId(fishId, user.id())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Fish not found"));
        if (!record.active) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Fish not found");
        }
        tanks.findByIdAndUserIdForUpdate(record.tankId, user.id())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Tank not found"));
        record.active = false;
        record.updatedAt = Instant.now();
        return ResponseEntity.noContent().build();
    }

    private Tank requireTank(UUID tankId, UUID userId) {
        return tanks.findByIdAndUserId(tankId, userId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Tank not found"));
    }

    private static CurrentUser currentUser(Authentication authentication) {
        if (authentication == null || !(authentication.getPrincipal() instanceof CurrentUser user)) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
        }
        return user;
    }

    private static FishResponse view(Fish fish) {
        return new FishResponse(fish.id, fish.tankId, fish.name, fish.notes, fish.active, fish.createdAt);
    }
}
