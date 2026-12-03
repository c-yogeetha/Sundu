package com.sundu.api.common;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ApiExceptionHandlerTest {
    private final ApiExceptionHandler handler = new ApiExceptionHandler();

    @Test
    void preservesResponseStatusExceptionStatusAndReason() {
        var response = handler.responseStatus(
                new ResponseStatusException(HttpStatus.GONE, "The upload link expired")
        );

        assertEquals(HttpStatus.GONE, response.getStatusCode());
        Map<?, ?> body = (Map<?, ?>) response.getBody();
        assertEquals(410, body.get("status"));
        assertEquals("The upload link expired", body.get("error"));
    }

    @Test
    void mapsInvalidArgumentsToBadRequest() {
        var response = handler.badRequest(new IllegalArgumentException("Invalid tank"));

        assertEquals(HttpStatus.BAD_REQUEST, response.getStatusCode());
        Map<?, ?> body = (Map<?, ?>) response.getBody();
        assertEquals("Invalid tank", body.get("error"));
    }
}
