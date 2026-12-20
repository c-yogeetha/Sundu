package com.sundu.api.auth;

import jakarta.servlet.http.HttpServletResponse;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseCookie;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Map;

@RestController
@RequestMapping("/api/auth")
public class AuthController {
    private static final int BCRYPT_MAX_PASSWORD_BYTES = 72;
    private static final int MAX_FAILED_LOGIN_ATTEMPTS = 5;
    private static final int MAX_TRACKED_LOGIN_IDENTITIES = 10_000;
    private static final Duration LOGIN_FAILURE_WINDOW = Duration.ofMinutes(10);

    private record LoginAttemptWindow(Instant startedAt, int attempts) {}

    public record RegisterRequest(
            @NotBlank @Size(max = 80) String name,
            @NotBlank @Email @Size(max = 254) String email,
            @NotBlank @Size(min = 8, max = 72) String password
    ) {}

    public record LoginRequest(
            @NotBlank @Email @Size(max = 254) String email,
            @NotBlank @Size(max = 72) String password
    ) {}

    private final UserRepository users;
    private final PasswordEncoder passwords;
    private final JwtService jwt;
    private final boolean secure;
    private final long sessionTtlSeconds;
    // Bounded access-ordered map: login spraying cannot grow process memory without limit.
    private final Map<String, LoginAttemptWindow> failedLogins =
            new LinkedHashMap<>(128, 0.75f, true);

    public AuthController(
            UserRepository users,
            PasswordEncoder passwords,
            JwtService jwt,
            @Value("${sundu.auth.cookie-secure:false}") boolean secure,
            @Value("${sundu.auth.session-ttl-seconds:2592000}") long sessionTtlSeconds
    ) {
        this.users = users;
        this.passwords = passwords;
        this.jwt = jwt;
        this.secure = secure;
        this.sessionTtlSeconds = sessionTtlSeconds;
    }

    @GetMapping("/csrf")
    public Map<String, String> csrf(CsrfToken token) {
        return Map.of("token", token.getToken());
    }

    @PostMapping("/register")
    public ResponseEntity<?> register(@Valid @RequestBody RegisterRequest request) {
        validatePasswordBytes(request.password());

        String email = normalizeEmail(request.email());
        if (users.findByEmailIgnoreCase(email).isPresent()) {
            return conflict();
        }

        User user = new User(
                request.name().trim(),
                email,
                passwords.encode(request.password())
        );

        try {
            // saveAndFlush catches the unique-email race before the response is written.
            user = users.saveAndFlush(user);
        } catch (DataIntegrityViolationException exception) {
            return conflict();
        }

        return loginResponse(user);
    }

    @PostMapping("/login")
    public ResponseEntity<?> login(@Valid @RequestBody LoginRequest request) {
        validatePasswordBytes(request.password());

        String email = normalizeEmail(request.email());
        if (isLoginRateLimited(email)) {
            return ResponseEntity.status(HttpStatus.TOO_MANY_REQUESTS)
                    .body(Map.of("error", "Too many failed login attempts. Try again later."));
        }

        User user = users.findByEmailIgnoreCase(email).orElse(null);
        if (user == null || !passwords.matches(request.password(), user.passwordHash)) {
            recordFailedLogin(email);
            return ResponseEntity.status(HttpStatus.UNAUTHORIZED)
                    .body(Map.of("error", "Email or password is incorrect"));
        }

        clearFailedLogins(email);
        return loginResponse(user);
    }

    @PostMapping("/logout")
    public ResponseEntity<?> logout() {
        return ResponseEntity.ok()
                .header(HttpHeaders.SET_COOKIE, sessionCookie("", 0).toString())
                .body(Map.of("message", "Signed out"));
    }

    @GetMapping("/me")
    public ResponseEntity<?> me(Authentication authentication) {
        if (authentication == null || !(authentication.getPrincipal() instanceof CurrentUser user)) {
            return ResponseEntity.status(HttpStatus.UNAUTHORIZED)
                    .body(Map.of("error", "Not signed in"));
        }

        return ResponseEntity.ok(publicUser(user.id(), user.name(), user.email()));
    }

    private boolean isLoginRateLimited(String email) {
        synchronized (failedLogins) {
            LoginAttemptWindow window = failedLogins.get(email);
            if (window == null) return false;
            if (!window.startedAt().plus(LOGIN_FAILURE_WINDOW).isAfter(Instant.now())) {
                failedLogins.remove(email);
                return false;
            }
            return window.attempts() >= MAX_FAILED_LOGIN_ATTEMPTS;
        }
    }

    private void recordFailedLogin(String email) {
        synchronized (failedLogins) {
            Instant now = Instant.now();
            LoginAttemptWindow previous = failedLogins.get(email);
            if (previous == null || !previous.startedAt().plus(LOGIN_FAILURE_WINDOW).isAfter(now)) {
                failedLogins.put(email, new LoginAttemptWindow(now, 1));
            } else {
                failedLogins.put(email, new LoginAttemptWindow(previous.startedAt(), previous.attempts() + 1));
            }
            while (failedLogins.size() > MAX_TRACKED_LOGIN_IDENTITIES) {
                String oldest = failedLogins.keySet().iterator().next();
                failedLogins.remove(oldest);
            }
        }
    }

    private void clearFailedLogins(String email) {
        synchronized (failedLogins) {
            failedLogins.remove(email);
        }
    }

    private ResponseEntity<?> loginResponse(User user) {
        return ResponseEntity.ok()
                .header(HttpHeaders.SET_COOKIE, sessionCookie(jwt.issue(user), sessionTtlSeconds).toString())
                .body(publicUser(user.id, user.name, user.email));
    }

    private ResponseCookie sessionCookie(String value, long maxAgeSeconds) {
        return ResponseCookie.from("SUNDU_SESSION", value)
                .httpOnly(true)
                .secure(secure)
                .sameSite(secure ? "None" : "Lax")
                .path("/")
                .maxAge(Duration.ofSeconds(maxAgeSeconds))
                .build();
    }

    private static Map<String, Object> publicUser(Object id, String name, String email) {
        return Map.of("id", id, "name", name, "email", email);
    }

    private static String normalizeEmail(String email) {
        return email.trim().toLowerCase(java.util.Locale.ROOT);
    }

    private static void validatePasswordBytes(String password) {
        if (password.getBytes(StandardCharsets.UTF_8).length > BCRYPT_MAX_PASSWORD_BYTES) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST,
                    "Password must not exceed 72 UTF-8 bytes"
            );
        }
    }

    private static ResponseEntity<?> conflict() {
        return ResponseEntity.status(HttpStatus.CONFLICT)
                .body(Map.of("error", "An account with this email already exists"));
    }
}
