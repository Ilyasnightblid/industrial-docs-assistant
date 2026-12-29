package fr.indus.api.document;

import fr.indus.api.Errors;
import fr.indus.api.security.CurrentUser;
import fr.indus.api.space.SpaceAccess;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.OffsetDateTime;
import java.util.HexFormat;
import java.util.List;
import java.util.UUID;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

@RestController
class DocumentController {

    private final JdbcClient jdbc;
    private final TransactionTemplate transaction;
    private final SpaceAccess access;
    private final FileStore files;

    DocumentController(JdbcClient jdbc, TransactionTemplate transaction, SpaceAccess access, FileStore files) {
        this.jdbc = jdbc;
        this.transaction = transaction;
        this.access = access;
        this.files = files;
    }

    record Document(UUID id, String title, String filename, String mimeType, String status,
            String errorMessage, OffsetDateTime createdAt) {
    }

    private record Stored(UUID spaceId, String filename, String storageKey, String mimeType) {
    }

    private static final String COLUMNS =
            "id, title, filename, mime_type, status, error_message, created_at";

    private static Document map(ResultSet rs, int row) throws SQLException {
        return new Document(rs.getObject("id", UUID.class), rs.getString("title"),
                rs.getString("filename"), rs.getString("mime_type"), rs.getString("status"),
                rs.getString("error_message"), rs.getObject("created_at", OffsetDateTime.class));
    }

    @PostMapping("/api/spaces/{spaceId}/documents")
    @ResponseStatus(HttpStatus.ACCEPTED)
    Document upload(@AuthenticationPrincipal Jwt jwt, @PathVariable UUID spaceId,
            @RequestParam MultipartFile file, @RequestParam(required = false) String title)
            throws IOException {
        UUID userId = CurrentUser.id(jwt);
        access.requireEditor(userId, spaceId);

        byte[] content = file.getBytes();
        String filename = baseName(file.getOriginalFilename());
        String mimeType = FileTypes.detect(content, filename)
                .orElseThrow(() -> Errors.of(HttpStatus.UNSUPPORTED_MEDIA_TYPE,
                        "Seuls les fichiers PDF, DOCX et Markdown sont acceptés."));
        String name = title == null || title.isBlank()
                ? filename.replaceFirst("\\.[^.]+$", "")
                : title.strip();

        String key = files.save(content);
        try {
            return transaction.execute(status -> {
                Document document = jdbc.sql("INSERT INTO app.document (space_id, title, filename, "
                                + "storage_key, mime_type, sha256, uploaded_by) "
                                + "VALUES (?, ?, ?, ?, ?, ?, ?) RETURNING " + COLUMNS)
                        .params(spaceId, name, filename, key, mimeType, sha256(content), userId)
                        .query(DocumentController::map)
                        .single();
                jdbc.sql("INSERT INTO app.ingestion_job (document_id) VALUES (?)")
                        .param(document.id())
                        .update();
                return document;
            });
        } catch (DuplicateKeyException e) {
            files.delete(key);
            throw Errors.of(HttpStatus.CONFLICT, "Ce fichier existe déjà dans cet espace.");
        } catch (RuntimeException e) {
            files.delete(key);
            throw e;
        }
    }

    @GetMapping("/api/spaces/{spaceId}/documents")
    List<Document> list(@AuthenticationPrincipal Jwt jwt, @PathVariable UUID spaceId) {
        access.requireReader(CurrentUser.id(jwt), spaceId);
        return jdbc.sql("SELECT " + COLUMNS + " FROM app.document WHERE space_id = ? ORDER BY title")
                .param(spaceId)
                .query(DocumentController::map)
                .list();
    }

    @GetMapping("/api/documents/{id}/file")
    ResponseEntity<Resource> file(@AuthenticationPrincipal Jwt jwt, @PathVariable UUID id) {
        Stored stored = find(id);
        access.requireReader(CurrentUser.id(jwt), stored.spaceId());
        var path = files.path(stored.storageKey());
        if (!Files.exists(path)) {
            throw Errors.notFound();
        }
        var disposition = ContentDisposition.attachment()
                .filename(stored.filename(), StandardCharsets.UTF_8)
                .build();
        return ResponseEntity.ok()
                .contentType(MediaType.parseMediaType(stored.mimeType()))
                .header(HttpHeaders.CONTENT_DISPOSITION, disposition.toString())
                .body(new FileSystemResource(path));
    }

    @DeleteMapping("/api/documents/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    void delete(@AuthenticationPrincipal Jwt jwt, @PathVariable UUID id) {
        Stored stored = find(id);
        access.requireEditor(CurrentUser.id(jwt), stored.spaceId());
        // Chunks and jobs follow by cascade; old answers keep their copied title and excerpt.
        jdbc.sql("DELETE FROM app.document WHERE id = ?").param(id).update();
        files.delete(stored.storageKey());
    }

    private Stored find(UUID id) {
        return jdbc.sql("SELECT space_id, filename, storage_key, mime_type FROM app.document WHERE id = ?")
                .param(id)
                .query((rs, i) -> new Stored(rs.getObject(1, UUID.class), rs.getString(2),
                        rs.getString(3), rs.getString(4)))
                .optional()
                .orElseThrow(Errors::notFound);
    }

    private static String baseName(String name) {
        if (name == null || name.isBlank()) {
            return "document";
        }
        return name.substring(Math.max(name.lastIndexOf('/'), name.lastIndexOf('\\')) + 1);
    }

    private static String sha256(byte[] content) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(content));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }
}
