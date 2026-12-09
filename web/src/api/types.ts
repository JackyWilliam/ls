// The shapes web_server.py sends. A paper is the dict main.py holds, so every field the
// research code did not fill in is optional.

export type CitationStyle = "APA" | "MLA" | "Chicago";
export type ChatTool = "rephrase" | "summary" | "add_doi" | "citations" | "export";
export type Phase = "initial" | "searching" | "results" | "empty" | "error";

export interface Paper {
  position: number;
  title: string;
  link: string;
  doi?: string;
  arxiv_id?: string;
  authors?: string[];
  year?: string;
  abstract?: string;
  numbered_abstract?: string;
  fits?: boolean;
  strict?: boolean;
  reason?: string;
  recommended?: boolean;
  weaker?: boolean;
}

export interface Turn {
  role: "user" | "litscout";
  text: string;
  tool: string;
  ok: boolean;
}

export interface Session {
  spoken: string;
  question: string;
  entries: string[];
  papers: Paper[];
  summary: string | null;
  length: number;
  style: CitationStyle;
  mode: string | null;
  thread: Turn[];
}

export interface SessionResponse {
  busy: boolean;
  session: Session | null;
}

export interface ChatResponse {
  reply: string;
  tool: string;
  session: Session;
}

export interface ResearchBody {
  question: string;
  papers: string[];
  mode?: "compare";
  selected_papers?: string[];
}

export interface ChatBody {
  message: string;
  tool?: ChatTool;
  length?: number;
  style?: CitationStyle;
  file_name?: string;
}
