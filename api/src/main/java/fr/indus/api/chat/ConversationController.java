package fr.indus.api.chat;

import fr.indus.api.Errors;
import fr.indus.api.security.CurrentUser;
import java.time.OffsetDateTime;
import java.util.List;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ConversationController {

    private final JdbcClient jdbc;
    private final Conversations conversations;

    ConversationController(JdbcClient jdbc, Conversations conversations) {
        this.jdbc = jdbc;
        this.conversations = conversations;
    }

    record Conversation(UUID id, String title, OffsetDateTime createdAt) {
    }

    record Message(UUID id, String role, String content, String feedback, OffsetDateTime createdAt,
            List<Source> sources) {
    }

    record Feedback(String value) {
    }

    @PostMapping("/api/conversations")
    @ResponseStatus(HttpStatus.CREATED)
    Conversation create(@AuthenticationPrincipal Jwt jwt) {
        return jdbc.sql("INSERT INTO app.conversation (user_id, title) VALUES (?, 'Nouvelle conversation') "
                        + "RETURNING id, title, created_at")
                .param(CurrentUser.id(jwt))
                .query((rs, i) -> new Conversation(rs.getObject(1, UUID.class), rs.getString(2),
                        rs.getObject(3, OffsetDateTime.class)))
                .single();
    }

    @GetMapping("/api/conversations")
    List<Conversation> list(@AuthenticationPrincipal Jwt jwt) {
        return jdbc.sql("SELECT id, title, created_at FROM app.conversation WHERE user_id = ? "
                        + "ORDER BY created_at DESC")
                .param(CurrentUser.id(jwt))
                .query((rs, i) -> new Conversation(rs.getObject(1, UUID.class), rs.getString(2),
                        rs.getObject(3, OffsetDateTime.class)))
                .list();
    }

    @GetMapping("/api/conversations/{id}/messages")
    List<Message> messages(@AuthenticationPrincipal Jwt jwt, @PathVariable UUID id) {
        conversations.requireOwner(CurrentUser.id(jwt), id);
        return jdbc.sql("SELECT id, role, content, feedback, created_at FROM app.message "
                        + "WHERE conversation_id = ? ORDER BY created_at, id")
                .param(id)
                .query((rs, i) -> new Message(rs.getObject(1, UUID.class), rs.getString(2),
                        rs.getString(3), rs.getString(4), rs.getObject(5, OffsetDateTime.class),
                        conversations.sources(rs.getObject(1, UUID.class))))
                .list();
    }

    @PostMapping("/api/messages/{id}/feedback")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    void feedback(@AuthenticationPrincipal Jwt jwt, @PathVariable UUID id, @RequestBody Feedback feedback) {
        if (!"UP".equals(feedback.value()) && !"DOWN".equals(feedback.value())) {
            throw Errors.of(HttpStatus.BAD_REQUEST, "La valeur doit être UP ou DOWN.");
        }
        int updated = jdbc.sql("UPDATE app.message m SET feedback = ? FROM app.conversation c "
                        + "WHERE m.id = ? AND m.role = 'ASSISTANT' AND c.id = m.conversation_id "
                        + "AND c.user_id = ?")
                .params(feedback.value(), id, CurrentUser.id(jwt))
                .update();
        if (updated == 0) {
            throw Errors.notFound();
        }
    }
}
