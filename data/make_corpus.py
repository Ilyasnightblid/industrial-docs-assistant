"""Build the fictional corpus (PDF, DOCX, Markdown) from data/corpus_src.

Every document carries the mention "Document fictif". The output is committed.
Run it in a container: see scripts/make_corpus.sh.
"""

import json
from pathlib import Path
from xml.sax.saxutils import escape

from docx import Document
from reportlab import rl_config
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate

ROOT = Path(__file__).resolve().parent
MENTION = "Document fictif - données inventées à des fins de démonstration."
BREAK = "<!-- pagebreak -->"

rl_config.invariant = 1  # reproducible PDF output


def blocks(body: str):
    """Yield (kind, text) for each non-empty line of a source file."""
    for line in body.splitlines():
        line = line.strip()
        if not line:
            continue
        if line == BREAK:
            yield "break", ""
        elif line.startswith("## "):
            yield "h2", line[3:]
        elif line.startswith("# "):
            yield "h1", line[2:]
        else:
            yield "p", line


def write_pdf(path: Path, title: str, body: str) -> None:
    styles = getSampleStyleSheet()
    style = {"h1": styles["Title"], "h2": styles["Heading2"], "p": styles["BodyText"]}

    def footer(canvas, doc):
        canvas.setFont("Helvetica", 8)
        canvas.drawString(72, 36, f"{MENTION}  Page {doc.page}")

    story = [
        PageBreak() if kind == "break" else Paragraph(escape(text), style[kind])
        for kind, text in blocks(body)
    ]
    SimpleDocTemplate(str(path), pagesize=A4, title=title).build(
        story, onFirstPage=footer, onLaterPages=footer
    )


def write_docx(path: Path, body: str) -> None:
    doc = Document()
    for kind, text in blocks(body):
        if kind == "h1":
            doc.add_heading(text, level=1)
            doc.add_paragraph(MENTION)
        elif kind == "h2":
            doc.add_heading(text, level=2)
        elif kind == "p":
            doc.add_paragraph(text)
    doc.save(path)


def write_md(path: Path, body: str) -> None:
    title, rest = body.strip().split("\n", 1)
    path.write_text(f"{title}\n\n_{MENTION}_\n{rest}\n", encoding="utf-8", newline="\n")


def main() -> None:
    out = ROOT / "corpus"
    out.mkdir(exist_ok=True)
    manifest = []
    for source in sorted((ROOT / "corpus_src").glob("*.md")):
        header, body = source.read_text(encoding="utf-8").split("===\n", 1)
        meta = dict(line.split(": ", 1) for line in header.strip().splitlines())
        target = out / f"{source.stem}.{meta['format']}"
        if meta["format"] == "pdf":
            write_pdf(target, meta["title"], body)
        elif meta["format"] == "docx":
            write_docx(target, body)
        else:
            write_md(target, body)
        manifest.append({"file": target.name, "space": meta["space"], "title": meta["title"]})
    (out / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"{len(manifest)} documents written to {out}")


if __name__ == "__main__":
    main()
