import type { ChatBody, ChatResponse, ResearchBody, SessionResponse } from "./types";

export interface Api {
  getSession(): Promise<SessionResponse>;
  research(body: ResearchBody): Promise<SessionResponse>;
  chat(body: ChatBody): Promise<ChatResponse>;
  clearSession(): Promise<SessionResponse>;
}

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function call<T>(path: string, body?: unknown, method?: string): Promise<T> {
  let response: Response;
  try {
    // No timeout on purpose: a search takes a minute or more, and the server answers when it is done.
    response = await fetch(path, {
      method: method ?? (body === undefined ? "GET" : "POST"),
      headers: { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "The LitScout server could not be reached. Is web_server.py running?");
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = data?.detail;
    // web_server.py sends one sentence; FastAPI's own input checks send a list of problems.
    const message =
      typeof detail === "string"
        ? detail
        : Array.isArray(detail)
          ? detail.map((problem: { msg?: string }) => problem.msg).join("; ")
          : `The server answered with HTTP ${response.status}.`;
    throw new ApiError(response.status, message);
  }
  return data as T;
}

export const httpApi: Api = {
  getSession: () => call<SessionResponse>("/api/session"),
  research: (body) => call<SessionResponse>("/api/research", body),
  chat: (body) => call<ChatResponse>("/api/chat", body),
  clearSession: () => call<SessionResponse>("/api/session", undefined, "DELETE"),
};
