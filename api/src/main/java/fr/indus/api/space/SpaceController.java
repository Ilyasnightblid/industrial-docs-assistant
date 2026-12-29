package fr.indus.api.space;

import fr.indus.api.security.CurrentUser;
import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class SpaceController {

    private final JdbcClient jdbc;

    SpaceController(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    record Space(UUID id, String name, String role) {
    }

    @GetMapping("/api/spaces")
    List<Space> spaces(@AuthenticationPrincipal Jwt jwt) {
        return jdbc.sql("SELECT s.id, s.name, m.role FROM app.space s "
                        + "JOIN app.space_member m ON m.space_id = s.id "
                        + "WHERE m.user_id = ? ORDER BY s.name")
                .param(CurrentUser.id(jwt))
                .query((rs, i) -> new Space(rs.getObject(1, UUID.class), rs.getString(2), rs.getString(3)))
                .list();
    }
}
