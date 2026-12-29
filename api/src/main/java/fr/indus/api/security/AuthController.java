package fr.indus.api.security;

import fr.indus.api.Errors;
import java.time.Duration;
import java.time.Instant;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.oauth2.jose.jws.MacAlgorithm;
import org.springframework.security.oauth2.jwt.JwsHeader;
import org.springframework.security.oauth2.jwt.JwtClaimsSet;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtEncoderParameters;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
class AuthController {

    private static final Duration LIFETIME = Duration.ofHours(8);

    private final JdbcClient jdbc;
    private final PasswordEncoder passwords;
    private final JwtEncoder jwt;
    private final String unknownUserHash;

    AuthController(JdbcClient jdbc, PasswordEncoder passwords, JwtEncoder jwt) {
        this.jdbc = jdbc;
        this.passwords = passwords;
        this.jwt = jwt;
        this.unknownUserHash = passwords.encode(UUID.randomUUID().toString());
    }

    record Login(String email, String password) {
    }

    record Token(String token, long expiresIn) {
    }

    private record User(UUID id, String passwordHash) {
    }

    @PostMapping("/api/auth/login")
    Token login(@RequestBody Login login) {
        var user = jdbc.sql("SELECT id, password_hash FROM app.app_user WHERE email = ?")
                .param(login.email())
                .query((rs, i) -> new User(rs.getObject(1, UUID.class), rs.getString(2)))
                .optional();
        // Verify a hash even for an unknown email, so timing does not reveal which accounts exist.
        boolean ok = passwords.matches(
                login.password() == null ? "" : login.password(),
                user.map(User::passwordHash).orElse(unknownUserHash));
        if (!ok || user.isEmpty()) {
            throw Errors.of(HttpStatus.UNAUTHORIZED, "Adresse ou mot de passe incorrect.");
        }
        var now = Instant.now();
        var claims = JwtClaimsSet.builder()
                .subject(user.get().id().toString())
                .issuedAt(now)
                .expiresAt(now.plus(LIFETIME))
                .build();
        var header = JwsHeader.with(MacAlgorithm.HS256).build();
        var token = jwt.encode(JwtEncoderParameters.from(header, claims)).getTokenValue();
        return new Token(token, LIFETIME.toSeconds());
    }
}
