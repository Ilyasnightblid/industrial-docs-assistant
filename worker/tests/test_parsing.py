"""Real Docling parsing. Skipped when the heavy `parse` dependencies are not installed."""

import pytest

from worker_service.parsing import parse

pytest.importorskip("docling")


def test_a_stored_file_without_extension_is_parsed(tmp_path):
    path = tmp_path / "0b407e7a"
    path.write_text("# Titre\n\n## Réglage\nLa pression est de 7 bar.\n", encoding="utf-8")
    blocks = parse(path, "text/markdown", "Fiche")
    assert [b.text for b in blocks] == ["La pression est de 7 bar."]
