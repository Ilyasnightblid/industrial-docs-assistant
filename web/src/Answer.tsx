import Markdown from "react-markdown";
import type { Source } from "./api";

/** Turns each [n] that matches a source into a link handled as a button. */
export function linkCitations(text: string, sources: Source[]): string {
  return text.replace(/\[(\d+)\]/g, (marker, n) =>
    sources.some((s) => s.n === Number(n)) ? `[\\[${n}\\]](#source-${n})` : marker,
  );
}

type Props = { text: string; sources: Source[]; onOpen: (source: Source) => void };

// react-markdown ignores raw HTML unless a plugin enables it: do not add one.
export default function Answer({ text, sources, onOpen }: Props) {
  return (
    <Markdown
      components={{
        a({ href, children }) {
          const source = sources.find((s) => href === `#source-${s.n}`);
          return source ? (
            <button className="cite" onClick={() => onOpen(source)}>
              {children}
            </button>
          ) : (
            <span>{children}</span>
          );
        },
        img: () => null,
      }}
    >
      {linkCitations(text, sources)}
    </Markdown>
  );
}
