package com.sundu.api;

import com.sundu.api.auth.JwtService;
import com.sundu.api.auth.User;
import org.junit.jupiter.api.Test;
import java.util.UUID;
import static org.junit.jupiter.api.Assertions.*;

class JwtServiceTest {
    private final JwtService jwt = new JwtService("unit-test-secret-that-is-at-least-32-characters-long");
    @Test void issuedTokenResolvesTheUserId() {
        User user = new User("Test Fishkeeper", "test@example.com", "not-a-real-password-hash");
        assertEquals(user.id, jwt.verify(jwt.issue(user)));
    }
    @Test void alteredTokenIsRejected() {
        User user = new User("Test Fishkeeper", "test@example.com", "not-a-real-password-hash");
        String token = jwt.issue(user);
        assertNull(jwt.verify(token.substring(0, token.length()-1) + (token.endsWith("a") ? "b" : "a")));
    }
    @Test void malformedTokenIsRejected() { assertNull(jwt.verify("not-a-jwt")); }
}
