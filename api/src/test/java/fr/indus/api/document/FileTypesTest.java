package fr.indus.api.document;

import static org.assertj.core.api.Assertions.assertThat;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;
import org.junit.jupiter.api.Test;

class FileTypesTest {

    private static byte[] zipWith(String entry) throws IOException {
        var bytes = new ByteArrayOutputStream();
        try (var zip = new ZipOutputStream(bytes)) {
            zip.putNextEntry(new ZipEntry(entry));
            zip.write('x');
        }
        return bytes.toByteArray();
    }

    @Test
    void detectsPdfFromContentWhateverTheName() {
        byte[] pdf = "%PDF-1.7 ...".getBytes(StandardCharsets.US_ASCII);
        assertThat(FileTypes.detect(pdf, "note.txt")).contains(FileTypes.PDF);
    }

    @Test
    void detectsDocxButRejectsAnotherZip() throws IOException {
        assertThat(FileTypes.detect(zipWith("word/document.xml"), "a.docx")).contains(FileTypes.DOCX);
        assertThat(FileTypes.detect(zipWith("evil.exe"), "a.docx")).isEmpty();
    }

    @Test
    void acceptsMarkdownTextOnly() {
        byte[] text = "# Titre é".getBytes(StandardCharsets.UTF_8);
        assertThat(FileTypes.detect(text, "a.MD")).contains(FileTypes.MARKDOWN);
        assertThat(FileTypes.detect(text, "a.pdf")).isEmpty();
        assertThat(FileTypes.detect(new byte[] {'M', 'Z', 0, 0}, "a.md")).isEmpty();
    }
}
