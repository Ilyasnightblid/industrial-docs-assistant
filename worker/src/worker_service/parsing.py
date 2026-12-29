"""Docling parsing into blocks of (heading path, text, page). OCR is disabled."""

from functools import lru_cache
from io import BytesIO
from pathlib import Path

from worker_service.chunking import Block

FORMATS = {
    "application/pdf": "pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx",
    "text/markdown": "md",
}


class UserError(Exception):
    """A failure whose message can be shown to the user."""


@lru_cache(maxsize=1)
def converter(timeout_seconds: int):
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption

    options = PdfPipelineOptions(do_ocr=False, document_timeout=timeout_seconds)
    return DocumentConverter(
        allowed_formats=[InputFormat.PDF, InputFormat.DOCX, InputFormat.MD],
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)},
    )


def parse(path: Path, mime_type: str, title: str, timeout_seconds: int = 300) -> list[Block]:
    from docling.datamodel.base_models import ConversionStatus, DocumentStream
    from docling_core.types.doc import SectionHeaderItem, TableItem, TextItem, TitleItem

    extension = FORMATS.get(mime_type)
    if extension is None:
        raise UserError("Format de fichier non pris en charge.")
    try:
        # Stored files have generated names without extension, so the type is given here.
        # Docling only accepts an in-memory stream; uploads are limited to 20 MB.
        stream = DocumentStream(name=f"document.{extension}", stream=BytesIO(path.read_bytes()))
        result = converter(timeout_seconds).convert(stream)
    except Exception as error:
        raise UserError("Le fichier est illisible ou endommagé.") from error
    if result.status != ConversionStatus.SUCCESS:
        raise UserError("La lecture du fichier a échoué ou a dépassé le temps autorisé.")

    document = result.document
    headings: dict[int, str] = {}
    blocks: list[Block] = []
    for item, _ in document.iterate_items():
        page = item.prov[0].page_no if getattr(item, "prov", None) else None
        if extension != "pdf":
            page = None  # DOCX and Markdown have no pages
        if isinstance(item, (TitleItem, SectionHeaderItem)):
            level = 0 if isinstance(item, TitleItem) else item.level
            headings = {k: v for k, v in headings.items() if k < level}
            headings[level] = item.text.strip()
            continue
        if isinstance(item, TableItem):
            text, is_table = item.export_to_markdown(doc=document), True
        elif isinstance(item, TextItem):
            text, is_table = item.text, False
        else:
            continue
        if not text.strip():
            continue
        path_parts = [title, *[v for _, v in sorted(headings.items()) if v != title]]
        blocks.append(Block(" > ".join(path_parts), text.strip(), page, is_table))
    if not blocks:
        raise UserError("Aucun texte trouvé. Les documents scannés ne sont pas pris en charge.")
    return blocks
