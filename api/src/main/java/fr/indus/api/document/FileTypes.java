package fr.indus.api.document;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.Optional;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

/** Detects the type of an uploaded file from its content, never from its declared type. */
public final class FileTypes {

    public static final String PDF = "application/pdf";
    public static final String DOCX =
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document";
    public static final String MARKDOWN = "text/markdown";

    private FileTypes() {
    }

    /**
     * @param content the whole file
     * @param filename used only to tell Markdown apart from other plain text
     */
    public static Optional<String> detect(byte[] content, String filename) {
        if (startsWith(content, "%PDF-")) {
            return Optional.of(PDF);
        }
        if (startsWith(content, "PK")) {
            return isWordDocument(content) ? Optional.of(DOCX) : Optional.empty();
        }
        boolean markdownName = filename != null && filename.toLowerCase().endsWith(".md");
        return markdownName && isText(content) ? Optional.of(MARKDOWN) : Optional.empty();
    }

    private static boolean startsWith(byte[] content, String prefix) {
        byte[] expected = prefix.getBytes(StandardCharsets.US_ASCII);
        if (content.length < expected.length) {
            return false;
        }
        for (int i = 0; i < expected.length; i++) {
            if (content[i] != expected[i]) {
                return false;
            }
        }
        return true;
    }

    private static boolean isWordDocument(byte[] content) {
        try (ZipInputStream zip = new ZipInputStream(new ByteArrayInputStream(content))) {
            for (ZipEntry entry = zip.getNextEntry(); entry != null; entry = zip.getNextEntry()) {
                if (entry.getName().equals("word/document.xml")) {
                    return true;
                }
            }
        } catch (IOException e) {
            return false;
        }
        return false;
    }

    private static boolean isText(byte[] content) {
        if (content.length == 0) {
            return false;
        }
        for (byte b : content) {
            if (b == 0) {
                return false;
            }
        }
        try {
            StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(content));
            return true;
        } catch (CharacterCodingException e) {
            return false;
        }
    }
}
