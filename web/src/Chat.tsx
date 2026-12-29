import { useEffect, useRef, useState, type FormEvent } from "react";
import * as api from "./api";
import Answer from "./Answer";

const STEPS: Record<string, string> = {
  search: "Recherche dans les documents…",
  tools: "Consultation des équipements…",
  writing: "Rédaction…",
};

type Draft = { question: string; text: string; sources: api.Source[]; step: string };

export default function Chat({ onOpen }: { onOpen: (source: api.Source) => void }) {
  const [conversations, setConversations] = useState<api.Conversation[]>([]);
  const [current, setCurrent] = useState("");
  const [history, setHistory] = useState<api.Message[]>([]);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [question, setQuestion] = useState("");
  const [error, setError] = useState("");
  const abort = useRef<AbortController | null>(null);

  useEffect(() => {
    api.conversations().then(setConversations, (e: Error) => setError(e.message));
    // Leaving the page cancels the stream, which cancels the generation.
    return () => abort.current?.abort();
  }, []);

  async function open(id: string) {
    abort.current?.abort();
    setCurrent(id);
    setDraft(null);
    setError("");
    setHistory(id ? await api.messages(id) : []);
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    const asked = question.trim();
    if (!asked || draft) return;
    setError("");
    setQuestion("");
    const controller = new AbortController();
    abort.current = controller;
    let next: Draft = { question: asked, text: "", sources: [], step: "search" };
    setDraft(next);
    try {
      const id = current || (await api.newConversation()).id;
      setCurrent(id);
      await api.ask(
        id,
        asked,
        ({ name, data }) => {
          const value = data as { text: string; step: string; message: string };
          if (name === "status") next = { ...next, step: value.step };
          if (name === "token") next = { ...next, text: next.text + value.text };
          if (name === "sources") next = { ...next, sources: data as api.Source[] };
          if (name === "retract") next = { ...next, text: value.text, sources: [] };
          if (name === "error") setError(value.message);
          setDraft(next);
        },
        controller.signal,
      );
      setHistory(await api.messages(id));
      setConversations(await api.conversations());
    } catch (e) {
      if (!controller.signal.aborted) setError((e as Error).message);
    } finally {
      if (abort.current === controller) setDraft(null);
    }
  }

  async function rate(message: api.Message, value: "UP" | "DOWN") {
    await api.sendFeedback(message.id, value);
    setHistory((list) => list.map((m) => (m.id === message.id ? { ...m, feedback: value } : m)));
  }

  return (
    <section className="chat">
      <label>
        Conversation
        <select value={current} onChange={(e) => void open(e.target.value)}>
          <option value="">Nouvelle conversation</option>
          {conversations.map((c) => (
            <option key={c.id} value={c.id}>
              {c.title}
            </option>
          ))}
        </select>
      </label>
      <div className="messages" aria-live="polite">
        {history.map((m) => (
          <article key={m.id} className={m.role}>
            {m.role === "USER" ? (
              <p>{m.content}</p>
            ) : (
              <>
                <Answer text={m.content} sources={m.sources} onOpen={onOpen} />
                <SourceList sources={m.sources} onOpen={onOpen} />
                <div className="feedback">
                  <button aria-pressed={m.feedback === "UP"} onClick={() => void rate(m, "UP")}>
                    Utile
                  </button>
                  <button aria-pressed={m.feedback === "DOWN"} onClick={() => void rate(m, "DOWN")}>
                    Inutile
                  </button>
                </div>
              </>
            )}
          </article>
        ))}
        {draft && (
          <>
            <article className="USER">
              <p>{draft.question}</p>
            </article>
            <article className="ASSISTANT">
              {!draft.text && <p>{STEPS[draft.step]}</p>}
              <Answer text={draft.text} sources={draft.sources} onOpen={onOpen} />
            </article>
          </>
        )}
      </div>
      {error && <p role="alert">{error}</p>}
      <form onSubmit={submit}>
        <input
          aria-label="Votre question"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Posez une question sur les documents"
          maxLength={4000}
        />
        <button type="submit" disabled={draft !== null}>
          Envoyer
        </button>
      </form>
    </section>
  );
}

function SourceList({ sources, onOpen }: { sources: api.Source[]; onOpen: (s: api.Source) => void }) {
  if (!sources.length) return null;
  return (
    <ol className="sources">
      {sources.map((s) => (
        <li key={s.n} value={s.n}>
          <button onClick={() => onOpen(s)}>
            {s.title}
            {s.page ? `, page ${s.page}` : ""}
          </button>
        </li>
      ))}
    </ol>
  );
}
