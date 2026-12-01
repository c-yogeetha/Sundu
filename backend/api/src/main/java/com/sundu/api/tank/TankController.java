package com.sundu.api.tank;
import com.sundu.api.auth.*;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.http.*;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import org.springframework.transaction.annotation.Transactional;
import java.math.BigDecimal;
import java.util.*;
@RestController @RequestMapping("/api/tanks")
public class TankController {
 public record TankRequest(@NotBlank @Size(max=100) String name,@Min(1) @Max(100) int fishCount,@DecimalMin("1.0") BigDecimal volume,@DecimalMin("0.0") @DecimalMax("40.0") BigDecimal temperature){}
 public record TankResponse(UUID id,String name,int fishCount,BigDecimal volume,BigDecimal temperature){}
 private final TankRepository tanks;private final UserRepository users;
 public TankController(TankRepository tanks,UserRepository users){this.tanks=tanks;this.users=users;}
 @GetMapping ResponseEntity<?> list(Authentication a){CurrentUser u=(CurrentUser)a.getPrincipal();return ResponseEntity.ok(tanks.findAllByUserIdOrderByCreatedAtDesc(u.id()).stream().map(this::view).toList());}
 @PostMapping ResponseEntity<?> create(@Valid @RequestBody TankRequest r,Authentication a){CurrentUser u=(CurrentUser)a.getPrincipal();User owner=users.findById(u.id()).orElseThrow();Tank t=tanks.save(new Tank(owner,r.name().trim(),r.fishCount(),r.volume(),r.temperature()));return ResponseEntity.status(HttpStatus.CREATED).body(view(t));}
 @Transactional @PutMapping("/{id}") ResponseEntity<?> update(@PathVariable UUID id,@Valid @RequestBody TankRequest r,Authentication a){CurrentUser u=(CurrentUser)a.getPrincipal();Tank t=tanks.findByIdAndUserId(id,u.id()).orElseThrow(()->new org.springframework.web.server.ResponseStatusException(HttpStatus.NOT_FOUND));t.name=r.name().trim();t.fishCount=r.fishCount();t.waterVolumeLitres=r.volume();t.temperatureC=r.temperature();return ResponseEntity.ok(view(t));}
 @DeleteMapping("/{id}") ResponseEntity<?> delete(@PathVariable UUID id,Authentication a){CurrentUser u=(CurrentUser)a.getPrincipal();Tank t=tanks.findByIdAndUserId(id,u.id()).orElseThrow(()->new org.springframework.web.server.ResponseStatusException(HttpStatus.NOT_FOUND));tanks.delete(t);return ResponseEntity.noContent().build();}
 private TankResponse view(Tank t){return new TankResponse(t.id,t.name,t.fishCount,t.waterVolumeLitres,t.temperatureC);}
}
