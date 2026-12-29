package fr.indus.api.document;

import fr.indus.api.AppProperties;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.UUID;
import org.springframework.stereotype.Component;

/** Files are stored under generated names; the user's file name is never used as a path. */
@Component
class FileStore {

    private final Path root;

    FileStore(AppProperties properties) {
        this.root = Path.of(properties.storageDir());
    }

    String save(byte[] content) {
        String key = UUID.randomUUID().toString();
        try {
            Files.createDirectories(root);
            Files.write(root.resolve(key), content);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
        return key;
    }

    Path path(String key) {
        return root.resolve(key);
    }

    void delete(String key) {
        try {
            Files.deleteIfExists(path(key));
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }
}
