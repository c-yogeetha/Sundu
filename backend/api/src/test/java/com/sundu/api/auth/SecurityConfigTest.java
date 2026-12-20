package com.sundu.api.auth;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;

import static org.junit.jupiter.api.Assertions.*;

class SecurityConfigTest {
    private static final String PRODUCTION_ORIGIN = "https://sundu-8g0.pages.dev";
    private static final String BRANCH_PREVIEW_ORIGIN = "https://ml-sundu-v3-pipeline.sundu-8g0.pages.dev";

    @Test
    void allowsProductionAndExactBranchPreviewOriginsWithCredentials() {
        CorsConfigurationSource source = new SecurityConfig().corsConfigurationSource(
                PRODUCTION_ORIGIN + ", " + BRANCH_PREVIEW_ORIGIN, true
        );
        CorsConfiguration config = source.getCorsConfiguration(new MockHttpServletRequest("OPTIONS", "/api/auth/login"));

        assertNotNull(config);
        assertEquals(PRODUCTION_ORIGIN, config.checkOrigin(PRODUCTION_ORIGIN));
        assertEquals(BRANCH_PREVIEW_ORIGIN, config.checkOrigin(BRANCH_PREVIEW_ORIGIN));
        assertNull(config.checkOrigin("https://attacker.example"));
        assertTrue(config.getAllowCredentials());
        assertTrue(config.getAllowedMethods().contains("POST"));
        assertTrue(config.getAllowedHeaders().contains("X-XSRF-TOKEN"));
    }

    @Test
    void ignoresEmptyOriginEntriesAndRejectsAnEmptyAllowList() {
        CorsConfigurationSource source = new SecurityConfig().corsConfigurationSource(
                ", " + PRODUCTION_ORIGIN + ",,", true
        );
        CorsConfiguration config = source.getCorsConfiguration(new MockHttpServletRequest("OPTIONS", "/api/auth/login"));
        assertEquals(1, config.getAllowedOrigins().size());
        assertThrows(IllegalStateException.class, () ->
                new SecurityConfig().corsConfigurationSource(" , , ", true)
        );
    }
}
