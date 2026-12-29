package fr.indus.api.space;

import fr.indus.api.Errors;
import java.util.List;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Component;

/** The only place that decides who may read or edit a space. Always read from the database. */
@Component
public class SpaceAccess {

    private final JdbcClient jdbc;

    SpaceAccess(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    public List<UUID> allowedSpaceIds(UUID userId) {
        return jdbc.sql("SELECT space_id FROM app.space_member WHERE user_id = ?")
                .param(userId)
                .query(UUID.class)
                .list();
    }

    /** 404 when the user is not a member, so the space is not revealed. */
    public void requireReader(UUID userId, UUID spaceId) {
        role(userId, spaceId);
    }

    public void requireEditor(UUID userId, UUID spaceId) {
        if (!"EDITOR".equals(role(userId, spaceId))) {
            throw Errors.of(HttpStatus.FORBIDDEN, "Droit d'édition requis sur cet espace.");
        }
    }

    private String role(UUID userId, UUID spaceId) {
        return jdbc.sql("SELECT role FROM app.space_member WHERE user_id = ? AND space_id = ?")
                .params(userId, spaceId)
                .query(String.class)
                .optional()
                .orElseThrow(Errors::notFound);
    }
}
