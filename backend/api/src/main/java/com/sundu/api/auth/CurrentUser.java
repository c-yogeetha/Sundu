package com.sundu.api.auth;
import java.util.UUID;
public record CurrentUser(UUID id, String name, String email) {}
