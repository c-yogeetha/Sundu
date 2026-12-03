package com.sundu.api.notifications;

import com.sundu.api.auth.CurrentUser;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.UUID;

@RestController
@RequestMapping("/api/notifications")
public class NotificationsController {
    public record NotificationResponse(
            UUID id,
            UUID analysisId,
            UUID eventId,
            String type,
            String title,
            String message,
            Instant readAt,
            Instant createdAt
    ) {}

    private final NotificationRepository notifications;

    public NotificationsController(NotificationRepository notifications) {
        this.notifications = notifications;
    }

    @GetMapping
    public Map<String, Object> list(Authentication authentication) {
        CurrentUser user = currentUser(authentication);
        List<NotificationResponse> items = notifications
                .findTop100ByUserIdOrderByCreatedAtDesc(user.id())
                .stream().map(NotificationsController::view).toList();
        return Map.of("items", items, "unreadCount", notifications.countByUserIdAndReadAtIsNull(user.id()));
    }

    @PatchMapping("/{notificationId}/read")
    @Transactional
    public NotificationResponse markRead(
            @PathVariable UUID notificationId,
            Authentication authentication
    ) {
        CurrentUser user = currentUser(authentication);
        Notification notification = notifications.findByIdAndUserId(notificationId, user.id())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Notification not found"));
        if (notification.readAt == null) {
            notification.readAt = Instant.now();
        }
        return view(notification);
    }

    @PatchMapping("/read-all")
    @Transactional
    public Map<String, Object> markAllRead(Authentication authentication) {
        CurrentUser user = currentUser(authentication);
        Instant now = Instant.now();
        notifications.findAllByUserIdAndReadAtIsNullOrderByCreatedAtDesc(user.id()).stream()
                .forEach(notification -> notification.readAt = now);
        return Map.of("message", "Notifications marked as read");
    }

    private static CurrentUser currentUser(Authentication authentication) {
        if (authentication == null || !(authentication.getPrincipal() instanceof CurrentUser user)) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
        }
        return user;
    }

    private static NotificationResponse view(Notification notification) {
        return new NotificationResponse(
                notification.id, notification.analysisId, notification.eventId, notification.type,
                notification.title, notification.message, notification.readAt, notification.createdAt
        );
    }
}
