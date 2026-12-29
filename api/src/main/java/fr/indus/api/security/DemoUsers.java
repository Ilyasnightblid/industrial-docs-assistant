package fr.indus.api.security;

import fr.indus.api.AppProperties;
import java.util.Map;
import java.util.UUID;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/** Fictional accounts, created only when SEED_DEMO=true. */
@Component
class DemoUsers implements ApplicationRunner {

    private final JdbcClient jdbc;
    private final PasswordEncoder passwords;
    private final AppProperties properties;

    DemoUsers(JdbcClient jdbc, PasswordEncoder passwords, AppProperties properties) {
        this.jdbc = jdbc;
        this.passwords = passwords;
        this.properties = properties;
    }

    @Override
    @Transactional
    public void run(ApplicationArguments args) {
        if (!properties.seedDemo()) {
            return;
        }
        create("admin@demo.example", "ADMIN",
                Map.of("Maintenance", "EDITOR", "Qualité", "EDITOR", "Logistique", "EDITOR"));
        create("technicien@demo.example", "USER", Map.of("Maintenance", "READER"));
        create("qualite@demo.example", "USER", Map.of("Qualité", "EDITOR", "Maintenance", "READER"));
    }

    private void create(String email, String role, Map<String, String> memberships) {
        var id = jdbc.sql("INSERT INTO app.app_user (email, password_hash, role) VALUES (?, ?, ?) "
                        + "ON CONFLICT (email) DO NOTHING RETURNING id")
                .params(email, passwords.encode(properties.demoPassword()), role)
                .query(UUID.class)
                .optional();
        id.ifPresent(userId -> memberships.forEach((space, memberRole) -> jdbc
                .sql("INSERT INTO app.space_member (user_id, space_id, role) "
                        + "SELECT ?, id, ? FROM app.space WHERE name = ?")
                .params(userId, memberRole, space)
                .update()));
    }
}
