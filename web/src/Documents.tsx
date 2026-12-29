import { useCallback, useEffect, useState } from "react";
import * as api from "./api";

const STATUS = { PENDING: "en attente", PROCESSING: "traitement", READY: "prêt", FAILED: "échec" };

export default function Documents() {
  const [spaces, setSpaces] = useState<api.Space[]>([]);
  const [spaceId, setSpaceId] = useState("");
  const [documents, setDocuments] = useState<api.Doc[]>([]);
  const [error, setError] = useState("");
  const space = spaces.find((s) => s.id === spaceId);

  useEffect(() => {
    api.spaces().then((list) => {
      setSpaces(list);
      setSpaceId(list[0]?.id ?? "");
    }, (e: Error) => setError(e.message));
  }, []);

  const refresh = useCallback(async () => {
    if (!spaceId) return;
    try {
      setDocuments(await api.documents(spaceId));
    } catch (e) {
      setError((e as Error).message);
    }
  }, [spaceId]);

  useEffect(() => {
    void refresh();
    // Live status while documents are being processed.
    const timer = setInterval(() => void refresh(), 3000);
    return () => clearInterval(timer);
  }, [refresh]);

  async function run(action: () => Promise<unknown>) {
    setError("");
    try {
      await action();
      await refresh();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <section className="documents">
      <label>
        Espace
        <select value={spaceId} onChange={(e) => setSpaceId(e.target.value)}>
          {spaces.map((s) => (
            <option key={s.id} value={s.id}>
              {s.name}
            </option>
          ))}
        </select>
      </label>
      {space?.role === "EDITOR" && (
        <label>
          Ajouter un document (PDF, DOCX, Markdown)
          <input
            type="file"
            accept=".pdf,.docx,.md"
            onChange={(e) => {
              const file = e.target.files?.[0];
              e.target.value = "";
              if (file) void run(() => api.upload(spaceId, file));
            }}
          />
        </label>
      )}
      {error && <p role="alert">{error}</p>}
      <ul>
        {documents.map((d) => (
          <li key={d.id}>
            <span>{d.title}</span>
            <span className={`status ${d.status}`} title={d.error_message ?? ""}>
              {STATUS[d.status]}
            </span>
            {space?.role === "EDITOR" && (
              <button
                aria-label={`Supprimer ${d.title}`}
                onClick={() => {
                  if (confirm(`Supprimer « ${d.title} » ?`)) void run(() => api.removeDocument(d.id));
                }}
              >
                ×
              </button>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
