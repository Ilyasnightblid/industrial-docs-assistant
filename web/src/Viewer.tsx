import { useEffect, useRef, useState } from "react";
import * as pdfjs from "pdfjs-dist";
import workerUrl from "pdfjs-dist/build/pdf.worker.min.mjs?url";
import { documentFile, type Source } from "./api";

pdfjs.GlobalWorkerOptions.workerSrc = workerUrl;

type Content =
  | { kind: "loading" }
  | { kind: "pdf"; data: ArrayBuffer }
  | { kind: "text"; text: string }
  | { kind: "file"; url: string }
  | { kind: "none"; message: string };

function PdfPage({ data, page }: { data: ArrayBuffer; page: number }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const [current, setCurrent] = useState(page);
  const [total, setTotal] = useState(0);
  useEffect(() => setCurrent(page), [page, data]);

  useEffect(() => {
    let cancelled = false;
    // pdf.js takes ownership of the buffer, so it gets a copy.
    const loading = pdfjs.getDocument({ data: data.slice(0) });
    void (async () => {
      const pdf = await loading.promise;
      const rendered = await pdf.getPage(Math.min(current, pdf.numPages));
      const viewport = rendered.getViewport({ scale: 1.2 });
      const target = canvas.current;
      if (cancelled || !target) return;
      setTotal(pdf.numPages);
      target.width = viewport.width;
      target.height = viewport.height;
      await rendered.render({ canvas: target, viewport }).promise;
    })().catch(() => undefined);
    return () => {
      cancelled = true;
      void loading.destroy();
    };
  }, [data, current]);

  return (
    <div>
      <div className="pager">
        <button disabled={current <= 1} onClick={() => setCurrent(current - 1)}>
          ←
        </button>
        <span>
          Page {current} / {total || "…"}
        </span>
        <button disabled={current >= total} onClick={() => setCurrent(current + 1)}>
          →
        </button>
      </div>
      <canvas ref={canvas} />
    </div>
  );
}

export default function Viewer({ source, onClose }: { source: Source; onClose: () => void }) {
  const [content, setContent] = useState<Content>({ kind: "loading" });

  useEffect(() => {
    let cancelled = false;
    let url = "";
    setContent({ kind: "loading" });
    void (async () => {
      let next: Content;
      try {
        if (!source.document_id) {
          next = {
            kind: "none",
            message: source.kind === "EQUIPMENT" ? "" : "Ce document a été supprimé.",
          };
        } else {
          const blob = await documentFile(source.document_id);
          if (blob.type === "application/pdf") {
            next = { kind: "pdf", data: await blob.arrayBuffer() };
          } else if (blob.type.startsWith("text/")) {
            next = { kind: "text", text: await blob.text() };
          } else {
            url = URL.createObjectURL(blob);
            next = { kind: "file", url };
          }
        }
      } catch (error) {
        next = { kind: "none", message: (error as Error).message };
      }
      if (!cancelled) setContent(next);
    })();
    return () => {
      cancelled = true;
      if (url) URL.revokeObjectURL(url);
    };
  }, [source]);

  return (
    <aside className="viewer">
      <header>
        <strong>
          [{source.n}] {source.title}
          {source.page ? `, page ${source.page}` : ""}
        </strong>
        <button onClick={onClose}>Fermer</button>
      </header>
      <blockquote>{source.excerpt}</blockquote>
      {content.kind === "loading" && <p>Chargement…</p>}
      {content.kind === "pdf" && <PdfPage data={content.data} page={source.page ?? 1} />}
      {content.kind === "text" && <pre>{content.text}</pre>}
      {content.kind === "file" && (
        <a href={content.url} download={`${source.title}.docx`}>
          Télécharger le document
        </a>
      )}
      {content.kind === "none" && <p>{content.message}</p>}
    </aside>
  );
}
