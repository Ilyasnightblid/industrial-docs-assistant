package fr.indus.api.chat;

import fr.indus.api.AppProperties;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.UUID;
import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;

/** Reads the server-sent events of the AI service. Closing the stream cancels the generation. */
@Component
class AiClient {

    record Turn(String role, String content) {
    }

    record ChatRequest(String question, List<Turn> history, List<UUID> allowedSpaceIds, String requestId) {
    }

    interface EventHandler {
        void event(String name, String data) throws IOException;
    }

    private final HttpClient http = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1)
            .connectTimeout(Duration.ofSeconds(5))
            .build();
    private final AppProperties properties;
    private final JsonMapper json;

    AiClient(AppProperties properties, JsonMapper json) {
        this.properties = properties;
        this.json = json;
    }

    void chat(ChatRequest body, EventHandler handler) throws IOException, InterruptedException {
        var request = HttpRequest.newBuilder(URI.create(properties.aiUrl() + "/internal/chat"))
                .timeout(Duration.ofMinutes(3))
                .header("Authorization", "Bearer " + properties.internalToken())
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(json.writeValueAsString(body)))
                .build();
        var response = http.send(request, HttpResponse.BodyHandlers.ofInputStream());
        try (var reader = new BufferedReader(
                new InputStreamReader(response.body(), StandardCharsets.UTF_8))) {
            if (response.statusCode() != 200) {
                throw new IOException("AI service answered " + response.statusCode());
            }
            String name = null;
            String line;
            while ((line = reader.readLine()) != null) {
                if (line.startsWith("event: ")) {
                    name = line.substring(7);
                } else if (line.startsWith("data: ") && name != null) {
                    handler.event(name, line.substring(6));
                    name = null;
                }
            }
        }
    }
}
