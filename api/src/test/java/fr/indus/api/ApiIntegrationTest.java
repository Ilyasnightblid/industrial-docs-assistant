package fr.indus.api;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.asyncDispatch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicReference;
import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.RequestBuilder;
import org.testcontainers.postgresql.PostgreSQLContainer;
import org.testcontainers.utility.DockerImageName;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Runs the API against the real migrations, connected as the restricted api_user role. */
@SpringBootTest(properties = {"app.seed-demo=true", "app.demo-password=test-password",
        "app.questions-per-minute=5"})
@AutoConfigureMockMvc
class ApiIntegrationTest {

    static final String MAINTENANCE = "00000000-0000-0000-0000-000000000001";
    static final String LOGISTIQUE = "00000000-0000-0000-0000-000000000003";

    static final PostgreSQLContainer POSTGRES = new PostgreSQLContainer(
            DockerImageName.parse("pgvector/pgvector:0.8.7-pg17").asCompatibleSubstituteFor("postgres"));
    static final HttpServer FAKE_AI;
    static final AtomicReference<String> AI_EVENTS = new AtomicReference<>("");
    static final AtomicReference<String> AI_REQUEST = new AtomicReference<>();

    static {
        POSTGRES.start();
        Flyway.configure()
                .dataSource(POSTGRES.getJdbcUrl(), POSTGRES.getUsername(), POSTGRES.getPassword())
                .locations("filesystem:../db/migrations")
                .placeholders(Map.of("api_password", "t-api", "ai_password", "t-ai",
                        "worker_password", "t-worker", "mcp_password", "t-mcp"))
                .load()
                .migrate();
        try {
            FAKE_AI = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        } catch (IOException e) {
            throw new IllegalStateException(e);
        }
        FAKE_AI.createContext("/internal/chat", exchange -> {
            AI_REQUEST.set(new String(exchange.getRequestBody().readAllBytes(), StandardCharsets.UTF_8));
            byte[] body = AI_EVENTS.get().getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().add("Content-Type", "text/event-stream");
            exchange.sendResponseHeaders(200, body.length);
            exchange.getResponseBody().write(body);
            exchange.close();
        });
        FAKE_AI.start();
    }

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) throws IOException {
        String storage = Files.createTempDirectory("files").toString();
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", () -> "api_user");
        registry.add("spring.datasource.password", () -> "t-api");
        registry.add("app.storage-dir", () -> storage);
        registry.add("app.ai-url", () -> "http://127.0.0.1:" + FAKE_AI.getAddress().getPort());
    }

    @Autowired
    MockMvc mvc;
    @Autowired
    JsonMapper json;

    private MvcResult call(RequestBuilder request) throws Exception {
        return mvc.perform(request).andReturn();
    }

    private int status(RequestBuilder request) throws Exception {
        return call(request).getResponse().getStatus();
    }

    private JsonNode body(MvcResult result) throws Exception {
        return json.readTree(result.getResponse().getContentAsString(StandardCharsets.UTF_8));
    }

    private String token(String email) throws Exception {
        var result = call(post("/api/auth/login").contentType(MediaType.APPLICATION_JSON)
                .content("{\"email\":\"" + email + "\",\"password\":\"test-password\"}"));
        return "Bearer " + body(result).path("token").asString();
    }

    private static MockMultipartFile markdown(String content) {
        return new MockMultipartFile("file", "note.md", "text/markdown",
                content.getBytes(StandardCharsets.UTF_8));
    }

    private String upload(String token, String space, String content) throws Exception {
        var result = call(multipart("/api/spaces/" + space + "/documents").file(markdown(content))
                .header("Authorization", token));
        assertThat(result.getResponse().getStatus()).isEqualTo(202);
        assertThat(body(result).path("status").asString()).isEqualTo("PENDING");
        return body(result).path("id").asString();
    }

    @Test
    void refusesWrongPasswordAndMissingToken() throws Exception {
        assertThat(status(post("/api/auth/login").contentType(MediaType.APPLICATION_JSON)
                .content("{\"email\":\"admin@demo.example\",\"password\":\"wrong\"}"))).isEqualTo(401);
        assertThat(status(get("/api/spaces"))).isEqualTo(401);
    }

    @Test
    void aUserWithoutRightsGetsNothingFromAnyDocumentEndpoint() throws Exception {
        String admin = token("admin@demo.example");
        String outsider = token("technicien@demo.example"); // member of Maintenance only
        String document = upload(admin, LOGISTIQUE, "# Secret logistique");

        assertThat(status(get("/api/spaces/" + LOGISTIQUE + "/documents")
                .header("Authorization", outsider))).isEqualTo(404);
        assertThat(status(multipart("/api/spaces/" + LOGISTIQUE + "/documents").file(markdown("x"))
                .header("Authorization", outsider))).isEqualTo(404);
        assertThat(status(get("/api/documents/" + document + "/file")
                .header("Authorization", outsider))).isEqualTo(404);
        assertThat(status(delete("/api/documents/" + document)
                .header("Authorization", outsider))).isEqualTo(404);
        assertThat(status(get("/api/documents/" + document + "/file")
                .header("Authorization", admin))).isEqualTo(200);
    }

    @Test
    void aReaderCanReadButNotChange() throws Exception {
        String admin = token("admin@demo.example");
        String reader = token("technicien@demo.example");
        String document = upload(admin, MAINTENANCE, "# Note lecteur");

        assertThat(status(get("/api/documents/" + document + "/file")
                .header("Authorization", reader))).isEqualTo(200);
        assertThat(status(multipart("/api/spaces/" + MAINTENANCE + "/documents").file(markdown("y"))
                .header("Authorization", reader))).isEqualTo(403);
        assertThat(status(delete("/api/documents/" + document)
                .header("Authorization", reader))).isEqualTo(403);
        assertThat(status(delete("/api/documents/" + document)
                .header("Authorization", admin))).isEqualTo(204);
        assertThat(status(get("/api/documents/" + document + "/file")
                .header("Authorization", admin))).isEqualTo(404);
    }

    @Test
    void rejectsDuplicatesAndUnknownContent() throws Exception {
        String admin = token("admin@demo.example");
        upload(admin, MAINTENANCE, "# Doublon");

        assertThat(status(multipart("/api/spaces/" + MAINTENANCE + "/documents")
                .file(markdown("# Doublon")).header("Authorization", admin))).isEqualTo(409);
        var binary = new MockMultipartFile("file", "virus.pdf", "application/pdf",
                new byte[] {'M', 'Z', 0, 0});
        assertThat(status(multipart("/api/spaces/" + MAINTENANCE + "/documents").file(binary)
                .header("Authorization", admin))).isEqualTo(415);
    }

    private String conversation(String token) throws Exception {
        return body(call(post("/api/conversations").header("Authorization", token))).path("id").asString();
    }

    private String ask(String token, String conversation) throws Exception {
        var result = call(post("/api/conversations/" + conversation + "/messages")
                .header("Authorization", token).contentType(MediaType.APPLICATION_JSON)
                .content("{\"question\":\"Couple de serrage ?\"}"));
        assertThat(result.getRequest().isAsyncStarted()).isTrue();
        result.getAsyncResult(10_000);
        return mvc.perform(asyncDispatch(result)).andReturn().getResponse()
                .getContentAsString(StandardCharsets.UTF_8);
    }

    private JsonNode answer(String token, String conversation) throws Exception {
        var messages = body(call(get("/api/conversations/" + conversation + "/messages")
                .header("Authorization", token)));
        assertThat(messages.size()).isEqualTo(2);
        return messages.get(1);
    }

    @Test
    void relaysTheStreamAndSavesAnswerWithSources() throws Exception {
        String reader = token("qualite@demo.example"); // Qualité and Maintenance
        String conversation = conversation(reader);
        AI_EVENTS.set("event: token\ndata: {\"text\":\"40 Nm \"}\n\n"
                + "event: token\ndata: {\"text\":\"[1]\"}\n\n"
                + "event: sources\ndata: [{\"n\":1,\"kind\":\"DOCUMENT\",\"document_id\":\""
                + UUID.randomUUID() + "\",\"title\":\"Manuel\",\"page\":2,\"excerpt\":\"40 Nm\"}]\n\n"
                + "event: done\ndata: {\"tokens_in\":10,\"tokens_out\":3}\n\n");

        String stream = ask(reader, conversation);

        assertThat(stream).contains("event:token", "event:sources", "event:done", "message_id");
        JsonNode saved = answer(reader, conversation);
        assertThat(saved.path("content").asString()).isEqualTo("40 Nm [1]");
        assertThat(saved.path("sources").get(0).path("title").asString()).isEqualTo("Manuel");
        // The space list comes from the database, never from the browser.
        assertThat(AI_REQUEST.get()).contains(MAINTENANCE).doesNotContain(LOGISTIQUE);

        String other = token("technicien@demo.example");
        assertThat(status(get("/api/conversations/" + conversation + "/messages")
                .header("Authorization", other))).isEqualTo(404);
        assertThat(status(post("/api/messages/" + saved.path("id").asString() + "/feedback")
                .header("Authorization", other).contentType(MediaType.APPLICATION_JSON)
                .content("{\"value\":\"UP\"}"))).isEqualTo(404);
        assertThat(status(post("/api/messages/" + saved.path("id").asString() + "/feedback")
                .header("Authorization", reader).contentType(MediaType.APPLICATION_JSON)
                .content("{\"value\":\"UP\"}"))).isEqualTo(204);
    }

    @Test
    void afterRetractOnlyTheRefusalIsSaved() throws Exception {
        String reader = token("technicien@demo.example");
        String conversation = conversation(reader);
        AI_EVENTS.set("event: token\ndata: {\"text\":\"texte retiré\"}\n\n"
                + "event: retract\ndata: {\"text\":\"Refus.\"}\n\n"
                + "event: done\ndata: {\"tokens_in\":1,\"tokens_out\":1}\n\n");

        ask(reader, conversation);

        JsonNode saved = answer(reader, conversation);
        assertThat(saved.path("content").asString()).isEqualTo("Refus.");
        assertThat(saved.path("sources").size()).isZero();
    }
}
