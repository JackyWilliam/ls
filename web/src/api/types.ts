// The shapes web_server.py sends. A paper is the dict main.py holds, so every field the
// research code did not fill in is optional.

export type CitationStyle = "APA" | "MLA" | "Chicago";
export type ChatTool = "rephrase" | "follow_up" | "summary" | "add_doi" | "citations" | "export";
export type Phase = "initial" | "searching" | "results" | "empty" | "error";

/** What main.describe() printed about one ranked paper. A part a tool could not make is null. */
export interface Description {
  explanation: string | null;
  quote: string | null;
  key_points: string | null;
  details: Partial<Record<"task" | "data" | "method" | "results", { value: string; quote: string }>> | null;
}

/** One recommended paper as checked by main.check_citations. */
export interface Report {
  given: string;
  status: "fits" | "unfit" | "broken" | "unchecked";
  note: string;
  title: string | null;
  link: string | null;
  position: number | null;
  reason: string | null;
}

/** The comparison or synthesis a search was asked for: its text, or why there is none. */
export interface Analysis {
  mode: string;
  heading: string | null;
  text: string | null;
  error: string | null;
}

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
  /** Missing for a paper added in the chat: the command line does not describe those either. */
  description?: Description;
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
  reports: Report[];
  arxiv_complete: boolean;
  analysis: Analysis | null;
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
  /** add_doi only: add a paper even though it does not fit the question. */
  add_anyway?: boolean;
}
