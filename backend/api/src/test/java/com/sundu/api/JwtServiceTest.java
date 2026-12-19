package com.sundu.api;

import com.sundu.api.auth.JwtService;
import com.sundu.api.auth.User;
import org.junit.jupiter.api.Test;
import java.util.UUID;
import static org.junit.jupiter.api.Assertions.*;

class JwtServiceTest {
    private static final long SESSION_TTL_SECONDS = 30L * 24 * 60 * 60;
    private final JwtService jwt = new JwtService("unit-test-secret-that-is-at-least-32-characters-long", SESSION_TTL_SECONDS);
    @Test void issuedTokenResolvesTheUserId() {
        User user = new User("Test Fishkeeper", "test@example.com", "not-a-real-password-hash");
        assertEquals(user.id, jwt.verify(jwt.issue(user)));
    }
    @Test void issuedTokenUsesConfiguredThirtyDayLifetime() {
        User user = new User("Test Fishkeeper", "test@example.com", "not-a-real-password-hash");
        long before = java.time.Instant.now().getEpochSecond();
        String payload = new String(java.util.Base64.getUrlDecoder().decode(jwt.issue(user).split("\\.")[1]), java.nio.charset.StandardCharsets.UTF_8);
        java.util.regex.Matcher expiry = java.util.regex.Pattern.compile("\\\"exp\\\":(\\d+)").matcher(payload);
        assertTrue(expiry.find());
        long expiresAt = Long.parseLong(expiry.group(1));
        assertTrue(expiresAt >= before + SESSION_TTL_SECONDS - 1);
        assertTrue(expiresAt <= before + SESSION_TTL_SECONDS + 2);
    }

    @Test void rejectsSessionLifetimeAboveThirtyDays() {
        assertThrows(IllegalStateException.class, () ->
                new JwtService("unit-test-secret-that-is-at-least-32-characters-long", SESSION_TTL_SECONDS + 1));
    }

    @Test void alteredTokenIsRejected() {
        User user = new User("Test Fishkeeper", "test@example.com", "not-a-real-password-hash");
        String token = jwt.issue(user);
        assertNull(jwt.verify(token.substring(0, token.length()-1) + (token.endsWith("a") ? "b" : "a")));
    }
    @Test void malformedTokenIsRejected() { assertNull(jwt.verify("not-a-jwt")); }
}
