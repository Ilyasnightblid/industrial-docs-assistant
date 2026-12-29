export type Space = { id: string; name: string; role: "READER" | "EDITOR" };
export type Doc = {
  id: string;
  title: string;
  filename: string;
  mime_type: string;
  status: "PENDING" | "PROCESSING" | "READY" | "FAILED";
  error_message: string | null;
};
export type Source = {
  n: number;
  kind: "DOCUMENT" | "EQUIPMENT";
  document_id: string | null;
  title: string;
  page: number | null;
  excerpt: string;
};
export type Message = {
  id: string;
  role: "USER" | "ASSISTANT";
  content: string;
  feedback: "UP" | "DOWN" | null;
  sources: Source[];
};
export type Conversation = { id: string; title: string };
export type ServerEvent = { name: string; data: unknown };

let token = sessionStorage.getItem("token");

export const isSignedIn = () => token !== null;

export function signOut() {
  token = null;
  sessionStorage.removeItem("token");
}

async function request(path: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (typeof init.body === "string") headers.set("Content-Type", "application/json");
  const response = await fetch(path, { ...init, headers });
  if (!response.ok) {
    if (response.status === 401 && token) {
      signOut();
      location.reload();
    }
    const problem = await response.json().catch(() => null);
    throw new Error(
      response.status === 413
        ? "Le fichier dépasse 20 Mo."
        : (problem?.detail ?? `Erreur ${response.status}`),
    );
  }
  return response;
}

const json = async <T>(path: string, init?: RequestInit) =>
  (await (await request(path, init)).json()) as T;

export async function signIn(email: string, password: string) {
  const result = await json<{ token: string }>("/api/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
  token = result.token;
  sessionStorage.setItem("token", token);
}

export const spaces = () => json<Space[]>("/api/spaces");
export const documents = (spaceId: string) => json<Doc[]>(`/api/spaces/${spaceId}/documents`);
export const documentFile = async (id: string) =>
  (await request(`/api/documents/${id}/file`)).blob();
export const removeDocument = (id: string) => request(`/api/documents/${id}`, { method: "DELETE" });
export const conversations = () => json<Conversation[]>("/api/conversations");
export const newConversation = () =>
  json<Conversation>("/api/conversations", { method: "POST" });
export const messages = (id: string) => json<Message[]>(`/api/conversations/${id}/messages`);
export const sendFeedback = (id: string, value: "UP" | "DOWN") =>
  request(`/api/messages/${id}/feedback`, { method: "POST", body: JSON.stringify({ value }) });

export async function upload(spaceId: string, file: File) {
  const body = new FormData();
  body.append("file", file);
  await request(`/api/spaces/${spaceId}/documents`, { method: "POST", body });
}

/** Splits complete server-sent events off the buffer and returns the unfinished rest. */
export function parseEvents(buffer: string): { events: ServerEvent[]; rest: string } {
  const blocks = buffer.split(/\r?\n\r?\n/);
  const rest = blocks.pop() ?? "";
  const events: ServerEvent[] = [];
  for (const block of blocks) {
    let name = "";
    const data: string[] = [];
    for (const line of block.split(/\r?\n/)) {
      if (line.startsWith("event:")) name = line.slice(6).trim();
      else if (line.startsWith("data:")) data.push(line.slice(5).replace(/^ /, ""));
    }
    if (name && data.length) events.push({ name, data: JSON.parse(data.join("\n")) });
  }
  return { events, rest };
}

/** EventSource cannot POST or send a header, so the stream is read by hand. */
export async function ask(
  conversationId: string,
  question: string,
  onEvent: (event: ServerEvent) => void,
  signal: AbortSignal,
) {
  const response = await request(`/api/conversations/${conversationId}/messages`, {
    method: "POST",
    body: JSON.stringify({ question }),
    signal,
  });
  const reader = response.body!.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) return;
    const parsed = parseEvents(buffer + value);
    buffer = parsed.rest;
    parsed.events.forEach(onEvent);
  }
}
