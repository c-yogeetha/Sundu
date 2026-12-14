package com.sundu.api.fish;

import com.sundu.api.auth.CurrentUser;
import com.sundu.api.auth.User;
import com.sundu.api.tank.Tank;
import com.sundu.api.tank.TankRepository;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.web.server.ResponseStatusException;

import java.math.BigDecimal;
import java.util.List;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

class FishControllerTest {
    private final FishRepository fish = mock(FishRepository.class);
    private final TankRepository tanks = mock(TankRepository.class);
    private User owner;
    private Tank tank;
    private UsernamePasswordAuthenticationToken authentication;

    @BeforeEach
    void setUp() {
        owner = new User("Fishkeeper", "fishkeeper@example.com", "hash");
        tank = new Tank(owner, "Main tank", 2, new BigDecimal("80"), new BigDecimal("25"));
        authentication = new UsernamePasswordAuthenticationToken(
                new CurrentUser(owner.id, owner.name, owner.email), null, List.of()
        );
        when(tanks.findByIdAndUserId(tank.id, owner.id)).thenReturn(Optional.of(tank));
        when(tanks.findByIdAndUserIdForUpdate(tank.id, owner.id)).thenReturn(Optional.of(tank));
    }

    @Test
    void createsFishOnlyWithinOwnedTankCapacity() {
        when(fish.existsByTankIdAndNameIgnoreCaseAndActiveTrue(tank.id, "Mori")).thenReturn(false);
        when(fish.countByTankIdAndUserIdAndActiveTrue(tank.id, owner.id)).thenReturn(1L);
        when(fish.save(any(Fish.class))).thenAnswer(invocation -> invocation.getArgument(0));

        var response = new FishController(fish, tanks).create(
                tank.id, new FishController.FishRequest(" Mori ", "Observe feeding"), authentication
        );

        assertEquals(HttpStatus.CREATED, response.getStatusCode());
        FishController.FishResponse body = (FishController.FishResponse) response.getBody();
        assertNotNull(body);
        assertEquals(tank.id, body.tankId());
        assertEquals("Mori", body.name());
        assertEquals("Observe feeding", body.notes());
    }

    @Test
    void rejectsFishWhenTankCapacityIsAlreadyReached() {
        when(fish.existsByTankIdAndNameIgnoreCaseAndActiveTrue(tank.id, "Mori")).thenReturn(false);
        when(fish.countByTankIdAndUserIdAndActiveTrue(tank.id, owner.id)).thenReturn(2L);

        ResponseStatusException error = assertThrows(ResponseStatusException.class,
                () -> new FishController(fish, tanks).create(
                        tank.id, new FishController.FishRequest("Mori", null), authentication
                ));

        assertEquals(HttpStatus.CONFLICT, error.getStatusCode());
        verify(fish, never()).save(any(Fish.class));
    }

    @Test
    void cannotListFishFromAnotherUsersTank() {
        when(tanks.findByIdAndUserId(tank.id, owner.id)).thenReturn(Optional.empty());
        when(tanks.findByIdAndUserIdForUpdate(tank.id, owner.id)).thenReturn(Optional.empty());

        ResponseStatusException error = assertThrows(ResponseStatusException.class,
                () -> new FishController(fish, tanks).list(tank.id, authentication));

        assertEquals(HttpStatus.NOT_FOUND, error.getStatusCode());
        verify(fish, never()).findAllByTankIdAndUserIdAndActiveTrueOrderByCreatedAtAsc(any(), any());
    }

    @Test
    void archivedFishNameCanBeRegisteredAgainBecauseOnlyActiveFishMustBeUnique() {
        when(fish.existsByTankIdAndNameIgnoreCaseAndActiveTrue(tank.id, "Mori")).thenReturn(false);
        when(fish.countByTankIdAndUserIdAndActiveTrue(tank.id, owner.id)).thenReturn(0L);
        when(fish.save(any(Fish.class))).thenAnswer(invocation -> invocation.getArgument(0));

        var response = new FishController(fish, tanks).create(
                tank.id, new FishController.FishRequest("Mori", null), authentication
        );

        assertEquals(HttpStatus.CREATED, response.getStatusCode());
        verify(tanks).findByIdAndUserIdForUpdate(tank.id, owner.id);
        verify(fish).existsByTankIdAndNameIgnoreCaseAndActiveTrue(tank.id, "Mori");
    }

    @Test
    void archivedFishCannotBeRenamedThroughTheActiveFishEndpoint() {
        Fish archived = new Fish(owner.id, tank.id, "Mori");
        archived.active = false;
        when(fish.findByIdAndUserId(archived.id, owner.id)).thenReturn(Optional.of(archived));

        ResponseStatusException error = assertThrows(ResponseStatusException.class,
                () -> new FishController(fish, tanks).rename(
                        archived.id, new FishController.FishRequest("Mori 2", null), authentication
                ));

        assertEquals(HttpStatus.NOT_FOUND, error.getStatusCode());
        verify(fish, never()).save(any(Fish.class));
    }
}
