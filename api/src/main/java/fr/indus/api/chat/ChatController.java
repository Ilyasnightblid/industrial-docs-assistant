package fr.indus.api.chat;

import fr.indus.api.Errors;
import fr.indus.api.security.CurrentUser;
import fr.indus.api.space.SpaceAccess;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;
import tools.jackson.core.type.TypeReference;
import tools.jackson.databind.json.JsonMapper;

/** Relays the AI events to the browser as they arrive, then saves the final answer. */
@RestController
class ChatController {

    private static final Logger log = LoggerFactory.getLogger(ChatController.class);

    private final Conversations conversations;
    private final SpaceAccess access;
    private final AiClient ai;
    private final RateLimiter limiter;
    private final JsonMapper json;

    ChatController(Conversations conversations, SpaceAccess access, AiClient ai, RateLimiter limiter,
            JsonMapper json) {
        this.conversations = conversations;
        this.access = access;
        this.ai = ai;
        this.limiter = limiter;
        this.json = json;
    }

    record Question(String question) {
    }

    @PostMapping(path = "/api/conversations/{id}/messages", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    SseEmitter ask(@AuthenticationPrincipal Jwt jwt, @PathVariable UUID id, @RequestBody Question body) {
        UUID userId = CurrentUser.id(jwt);
        conversations.requireOwner(userId, id);
        String question = body.question() == null ? "" : body.question().strip();
        if (question.isEmpty() || question.length() > 4000) {
            throw Errors.of(HttpStatus.BAD_REQUEST, "La question doit contenir de 1 à 4000 caractères.");
        }
        if (!limiter.tryAcquire(userId)) {
            throw Errors.of(HttpStatus.TOO_MANY_REQUESTS, "Trop de questions. Réessayez dans une minute.");
        }

        String requestId = UUID.randomUUID().toString();
        var request = new AiClient.ChatRequest(question, conversations.history(id, 6),
                // Computed from the database on every request.
                access.allowedSpaceIds(userId), requestId);
        conversations.addQuestion(id, question, requestId);

        var emitter = new SseEmitter(200_000L);
        Thread.ofVirtual().start(() -> relay(emitter, id, request));
        return emitter;
    }

    private void relay(SseEmitter emitter, UUID conversationId, AiClient.ChatRequest request) {
        long start = System.nanoTime();
        var text = new StringBuilder();
        var sources = new ArrayList<Source>();
        try {
            ai.chat(request, (name, data) -> {
                switch (name) {
                    case "token" -> text.append(json.readTree(data).path("text").asString());
                    case "retract" -> {
                        // Keep the refusal, never the withdrawn text or its sources.
                        text.setLength(0);
                        text.append(json.readTree(data).path("text").asString());
                        sources.clear();
                    }
                    case "sources" -> {
                        sources.clear();
                        sources.addAll(readSources(data));
                    }
                    case "done" -> {
                        var usage = json.readTree(data);
                        int latency = (int) ((System.nanoTime() - start) / 1_000_000);
                        int tokensIn = usage.path("tokens_in").asInt();
                        int tokensOut = usage.path("tokens_out").asInt();
                        UUID messageId = conversations.addAnswer(conversationId, text.toString(),
                                request.requestId(), latency, tokensIn, tokensOut, sources);
                        send(emitter, "done", json.writeValueAsString(Map.of("message_id", messageId,
                                "latency_ms", latency, "tokens_in", tokensIn, "tokens_out", tokensOut)));
                        return;
                    }
                    default -> {
                    }
                }
                send(emitter, name, data);
            });
            emitter.complete();
        } catch (IOException | RuntimeException e) {
            log.atWarn().addKeyValue("request_id", request.requestId())
                    .log("relay stopped: {}", e.getClass().getSimpleName());
            try {
                send(emitter, "error", "{\"code\":\"unavailable\",\"message\":"
                        + "\"Le service de réponse est indisponible.\"}");
                emitter.complete();
            } catch (IOException | IllegalStateException gone) {
                emitter.completeWithError(e);
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            emitter.complete();
        }
    }

    private List<Source> readSources(String data) {
        var mapper = json.rebuild()
                .propertyNamingStrategy(tools.jackson.databind.PropertyNamingStrategies.SNAKE_CASE)
                .build();
        return mapper.readValue(data, new TypeReference<List<Source>>() {
        });
    }

    /** Throws when the browser has gone, which closes the AI stream and cancels the LLM call. */
    private static void send(SseEmitter emitter, String name, String data) throws IOException {
        emitter.send(SseEmitter.event().name(name).data(data));
    }
}
