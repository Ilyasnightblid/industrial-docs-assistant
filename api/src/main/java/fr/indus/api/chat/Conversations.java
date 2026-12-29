package fr.indus.api.chat;

import fr.indus.api.Errors;
import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

@Component
class Conversations {

    private final JdbcClient jdbc;

    Conversations(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    void requireOwner(UUID userId, UUID conversationId) {
        jdbc.sql("SELECT id FROM app.conversation WHERE id = ? AND user_id = ?")
                .params(conversationId, userId)
                .query(UUID.class)
                .optional()
                .orElseThrow(Errors::notFound);
    }

    /** The last messages, oldest first. */
    List<AiClient.Turn> history(UUID conversationId, int limit) {
        return jdbc.sql("SELECT role, content FROM (SELECT role, content, created_at FROM app.message "
                        + "WHERE conversation_id = ? ORDER BY created_at DESC LIMIT ?) m ORDER BY created_at")
                .params(conversationId, limit)
                .query((rs, i) -> new AiClient.Turn(rs.getString(1), rs.getString(2)))
                .list();
    }

    @Transactional
    public void addQuestion(UUID conversationId, String question, String requestId) {
        jdbc.sql("UPDATE app.conversation SET title = ? WHERE id = ? "
                        + "AND NOT EXISTS (SELECT 1 FROM app.message WHERE conversation_id = ?)")
                .params(question.length() > 60 ? question.substring(0, 60) + "…" : question,
                        conversationId, conversationId)
                .update();
        jdbc.sql("INSERT INTO app.message (conversation_id, role, content, request_id) "
                        + "VALUES (?, 'USER', ?, ?)")
                .params(conversationId, question, requestId)
                .update();
    }

    @Transactional
    public UUID addAnswer(UUID conversationId, String content, String requestId, int latencyMs,
            int tokensIn, int tokensOut, List<Source> sources) {
        UUID messageId = jdbc.sql("INSERT INTO app.message (conversation_id, role, content, request_id, "
                        + "latency_ms, tokens_in, tokens_out) VALUES (?, 'ASSISTANT', ?, ?, ?, ?, ?) "
                        + "RETURNING id")
                .params(conversationId, content, requestId, latencyMs, tokensIn, tokensOut)
                .query(UUID.class)
                .single();
        for (Source source : sources) {
            // The sub-select keeps the source readable if the document was deleted meanwhile.
            jdbc.sql("INSERT INTO app.message_source (message_id, position, kind, document_id, title, "
                            + "page, excerpt) VALUES (?, ?, ?, (SELECT id FROM app.document WHERE id = ?), "
                            + "?, ?, ?)")
                    .params(messageId, source.n(), source.kind(), source.documentId(), source.title(),
                            source.page(), source.excerpt())
                    .update();
        }
        return messageId;
    }

    List<Source> sources(UUID messageId) {
        return jdbc.sql("SELECT position, kind, document_id, title, page, excerpt "
                        + "FROM app.message_source WHERE message_id = ? ORDER BY position")
                .param(messageId)
                .query((rs, i) -> new Source(rs.getInt(1), rs.getString(2), rs.getObject(3, UUID.class),
                        rs.getString(4), rs.getObject(5, Integer.class), rs.getString(6)))
                .list();
    }
}
