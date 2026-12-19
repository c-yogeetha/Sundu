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
import java.util.Map;

@RestController
@RequestMapping("/api/auth")
public class AuthController {
    private static final int BCRYPT_MAX_PASSWORD_BYTES = 72;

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

        User user = users.findByEmailIgnoreCase(normalizeEmail(request.email())).orElse(null);
        if (user == null || !passwords.matches(request.password(), user.passwordHash)) {
            return ResponseEntity.status(HttpStatus.UNAUTHORIZED)
                    .body(Map.of("error", "Email or password is incorrect"));
        }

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

    private ResponseEntity<?> loginResponse(User user) {
        return ResponseEntity.ok()
                .header(HttpHeaders.SET_COOKIE, sessionCookie(jwt.issue(user), sessionTtlSeconds).toString())
                .body(publicUser(user.id, user.name, user.email));
    }

    private ResponseCookie sessionCookie(String value, long maxAgeSeconds) {
        return ResponseCookie.from("SUNDU_SESSION", value)
                .httpOnly(true)
                .secure(secure)
                .sameSite("Lax")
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
