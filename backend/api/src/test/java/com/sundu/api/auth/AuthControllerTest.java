package com.sundu.api.auth;

import org.junit.jupiter.api.Test;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.web.server.ResponseStatusException;

import java.util.Optional;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

class AuthControllerTest {
    private final UserRepository users = mock(UserRepository.class);
    private final PasswordEncoder passwords = mock(PasswordEncoder.class);
    private final JwtService jwt = mock(JwtService.class);

    @Test
    void registrationNormalizesEmailHashesPasswordAndSetsSecureHttpOnlyCookie() {
        when(users.findByEmailIgnoreCase("fishkeeper@example.com")).thenReturn(Optional.empty());
        when(passwords.encode("password123")).thenReturn("bcrypt-hash");
        when(users.saveAndFlush(any(User.class))).thenAnswer(invocation -> invocation.getArgument(0));
        when(jwt.issue(any(User.class))).thenReturn("signed-session-token");

        AuthController controller = new AuthController(users, passwords, jwt, true, 30L * 24 * 60 * 60);
        var response = controller.register(new AuthController.RegisterRequest(
                " Fishkeeper ", "FISHKEEPER@EXAMPLE.COM ", "password123"
        ));

        assertEquals(HttpStatus.OK, response.getStatusCode());
        verify(passwords).encode("password123");
        verify(users).saveAndFlush(argThat(user ->
                user.email.equals("fishkeeper@example.com")
                        && user.name.equals("Fishkeeper")
                        && user.passwordHash.equals("bcrypt-hash")
        ));

        String cookie = response.getHeaders().getFirst(HttpHeaders.SET_COOKIE);
        assertNotNull(cookie);
        assertTrue(cookie.contains("HttpOnly"));
        assertTrue(cookie.contains("Secure"));
        assertTrue(cookie.contains("SameSite=None"));
        assertTrue(cookie.contains("Max-Age=2592000"));
    }

    @Test
    void localDevelopmentUsesLaxSessionCookies() {
        when(users.findByEmailIgnoreCase("fishkeeper@example.com")).thenReturn(Optional.empty());
        when(passwords.encode("password123")).thenReturn("bcrypt-hash");
        when(users.saveAndFlush(any(User.class))).thenAnswer(invocation -> invocation.getArgument(0));
        when(jwt.issue(any(User.class))).thenReturn("signed-session-token");

        AuthController controller = new AuthController(users, passwords, jwt, false, 30L * 24 * 60 * 60);
        var response = controller.register(new AuthController.RegisterRequest(
                "Fishkeeper", "fishkeeper@example.com", "password123"
        ));
        String cookie = response.getHeaders().getFirst(HttpHeaders.SET_COOKIE);
        assertNotNull(cookie);
        assertTrue(cookie.contains("SameSite=Lax"));
        assertFalse(cookie.contains("Secure"));
    }

    @Test
    void registrationReturnsConflictIfEmailAlreadyExists() {
        when(users.findByEmailIgnoreCase("fishkeeper@example.com"))
                .thenReturn(Optional.of(new User("Existing", "fishkeeper@example.com", "hash")));

        AuthController controller = new AuthController(users, passwords, jwt, false, 30L * 24 * 60 * 60);
        var response = controller.register(new AuthController.RegisterRequest(
                "Fishkeeper", "fishkeeper@example.com", "password123"
        ));

        assertEquals(HttpStatus.CONFLICT, response.getStatusCode());
        verify(users, never()).saveAndFlush(any(User.class));
        verify(passwords, never()).encode(anyString());
    }

    @Test
    void registrationReturnsConflictForConcurrentDuplicateInsert() {
        when(users.findByEmailIgnoreCase("fishkeeper@example.com")).thenReturn(Optional.empty());
        when(passwords.encode("password123")).thenReturn("bcrypt-hash");
        when(users.saveAndFlush(any(User.class))).thenThrow(new DataIntegrityViolationException("duplicate"));

        AuthController controller = new AuthController(users, passwords, jwt, false, 30L * 24 * 60 * 60);
        var response = controller.register(new AuthController.RegisterRequest(
                "Fishkeeper", "fishkeeper@example.com", "password123"
        ));

        assertEquals(HttpStatus.CONFLICT, response.getStatusCode());
    }


    @Test
    void loginThrottlesRepeatedFailuresWithoutLeakingAccountExistence() {
        when(users.findByEmailIgnoreCase("fishkeeper@example.com")).thenReturn(Optional.empty());
        AuthController controller = new AuthController(users, passwords, jwt, true, 30L * 24 * 60 * 60);
        AuthController.LoginRequest request = new AuthController.LoginRequest(
                "FISHKEEPER@example.com", "wrong-password"
        );

        for (int attempt = 0; attempt < 5; attempt++) {
            assertEquals(HttpStatus.UNAUTHORIZED, controller.login(request).getStatusCode());
        }
        assertEquals(HttpStatus.TOO_MANY_REQUESTS, controller.login(request).getStatusCode());
        verify(users, times(5)).findByEmailIgnoreCase("fishkeeper@example.com");
        verify(passwords, never()).matches(anyString(), anyString());
    }

    @Test
    void loginCooldownCannotBeBypassedByTryingTheCorrectPassword() {
        User user = new User("Fishkeeper", "fishkeeper@example.com", "bcrypt-hash");
        when(users.findByEmailIgnoreCase("fishkeeper@example.com")).thenReturn(Optional.empty(), Optional.of(user));
        when(passwords.matches("correct-password", "bcrypt-hash")).thenReturn(true);
        when(jwt.issue(user)).thenReturn("signed-session-token");
        AuthController controller = new AuthController(users, passwords, jwt, true, 30L * 24 * 60 * 60);

        AuthController.LoginRequest wrong = new AuthController.LoginRequest("fishkeeper@example.com", "wrong-password");
        for (int attempt = 0; attempt < 5; attempt++) {
            assertEquals(HttpStatus.UNAUTHORIZED, controller.login(wrong).getStatusCode());
        }
        assertEquals(HttpStatus.TOO_MANY_REQUESTS, controller.login(wrong).getStatusCode());

        AuthController.LoginRequest correct = new AuthController.LoginRequest("fishkeeper@example.com", "correct-password");
        // The cooldown applies to the whole account window, so a correct password
        // cannot be used to bypass the temporary lockout.
        assertEquals(HttpStatus.TOO_MANY_REQUESTS, controller.login(correct).getStatusCode());
    }

    @Test
    void rejectsPasswordLongerThanBcryptByteLimit() {
        AuthController controller = new AuthController(users, passwords, jwt, false, 30L * 24 * 60 * 60);
        var error = assertThrows(ResponseStatusException.class, () ->
                controller.register(new AuthController.RegisterRequest(
                        "Fishkeeper", "fishkeeper@example.com", "é".repeat(37)
                ))
        );

        assertEquals(HttpStatus.BAD_REQUEST, error.getStatusCode());
    }
}
