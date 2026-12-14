package com.sundu.api.notifications;

import com.sundu.api.auth.CurrentUser;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.web.server.ResponseStatusException;

import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class NotificationsControllerTest {
    private final NotificationRepository notifications = mock(NotificationRepository.class);
    private final UUID userId = UUID.randomUUID();
    private final UsernamePasswordAuthenticationToken authentication =
            new UsernamePasswordAuthenticationToken(new CurrentUser(userId, "Keeper", "keeper@example.test"), null, List.of());

    @Test
    void listReturnsOnlyTheAuthenticatedUsersNotificationsAndUnreadCount() {
        Notification item = new Notification();
        item.id = UUID.randomUUID();
        item.userId = userId;
        item.type = "ANALYSIS_READY";
        item.title = "Ready";
        item.message = "Your upload is ready";
        item.createdAt = Instant.now();

        when(notifications.findTop100ByUserIdOrderByCreatedAtDesc(userId)).thenReturn(List.of(item));
        when(notifications.countByUserIdAndReadAtIsNull(userId)).thenReturn(1L);

        Map<String, Object> result = new NotificationsController(notifications).list(authentication);

        @SuppressWarnings("unchecked")
        List<NotificationsController.NotificationResponse> responseItems =
                (List<NotificationsController.NotificationResponse>) result.get("items");
        assertEquals(1, responseItems.size());
        assertEquals(item.id, responseItems.get(0).id());
        assertEquals(item.title, responseItems.get(0).title());
        assertEquals(1L, result.get("unreadCount"));
        verify(notifications).findTop100ByUserIdOrderByCreatedAtDesc(userId);
        verify(notifications).countByUserIdAndReadAtIsNull(userId);
    }

    @Test
    void cannotMarkAnotherUsersNotificationAsRead() {
        UUID notificationId = UUID.randomUUID();
        when(notifications.findByIdAndUserId(notificationId, userId)).thenReturn(Optional.empty());

        ResponseStatusException error = assertThrows(ResponseStatusException.class,
                () -> new NotificationsController(notifications).markRead(notificationId, authentication));

        assertEquals(HttpStatus.NOT_FOUND, error.getStatusCode());
        verify(notifications, never()).save(any(Notification.class));
    }

    @Test
    void markAllReadUpdatesOnlyNotificationsReturnedForTheAuthenticatedUser() {
        Notification unread = new Notification();
        unread.id = UUID.randomUUID();
        unread.userId = userId;
        unread.type = "EVENT";
        unread.title = "Review";
        unread.message = "Please review an event";
        unread.createdAt = Instant.now();

        when(notifications.findAllByUserIdAndReadAtIsNullOrderByCreatedAtDesc(userId)).thenReturn(List.of(unread));

        Map<String, Object> response = new NotificationsController(notifications).markAllRead(authentication);

        assertEquals("Notifications marked as read", response.get("message"));
        assertNotNull(unread.readAt);
        verify(notifications).findAllByUserIdAndReadAtIsNullOrderByCreatedAtDesc(userId);
    }
}
