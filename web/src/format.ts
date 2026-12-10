import type { Paper } from "./api/types";

/** "Jane Doe", "Jane Doe and Kim Lee", or "Jane Doe et al.", followed by the year when there is one. */
export function byline(paper: Paper): string {
  const authors = paper.authors ?? [];
  const names =
    authors.length === 0 ? "Authors not given"
      : authors.length === 1 ? authors[0]
        : authors.length === 2 ? `${authors[0]} and ${authors[1]}`
          : `${authors[0]} et al.`;
  return paper.year ? `${names}, ${paper.year}` : names;
}

export interface Sentence {
  label: string;
  text: string;
}

/** The numbered abstract ("[S1] ...", one per line) as label/text pairs, the same labels the CLI's evidence uses. */
export function abstractSentences(paper: Paper): Sentence[] {
  const source = paper.numbered_abstract?.trim();
  if (!source) return paper.abstract ? [{ label: "", text: paper.abstract }] : [];
  return source.split("\n").map((line) => {
    const match = line.match(/^\[(S\d+)\]\s*(.*)$/);
    return match ? { label: match[1], text: match[2] } : { label: "", text: line };
  });
}

/** The ID the CLI's selected_papers understands, without the version so v1 and v2 match. */
export function paperKey(paper: Paper): string {
  return paper.arxiv_id ? paper.arxiv_id.replace(/v\d+$/, "") : paper.title;
}

export function elapsed(seconds: number): string {
  const minutes = Math.floor(seconds / 60);
  return `${minutes}:${String(seconds % 60).padStart(2, "0")}`;
}

export type Block =
  | { kind: "text"; text: string }
  | { kind: "list"; items: string[] }
  | { kind: "references"; heading: string; items: string[] }
  | { kind: "section"; heading: string; items: string[] };

/**
 * Splits a chat reply into paragraphs, bullet lists and a reference list, so the page can lay it out.
 * The text itself is shown exactly as the tool wrote it.
 */
export function replyBlocks(text: string): Block[] {
  return text.split(/\n{2,}/).map((chunk): Block => {
    const lines = chunk.split("\n").filter((line) => line.trim() !== "");
    if (lines.length > 0 && /^(References|Works Cited|Bibliography) \(/.test(lines[0])) {
      return { kind: "references", heading: lines[0], items: lines.slice(1) };
    }
    if (lines.length > 0 && lines.every((line) => line.startsWith("- "))) {
      return { kind: "list", items: lines.map((line) => line.slice(2)) };
    }
    // A titled list, as the cross-paper analysis writes its sections: "Shared findings:" then "- ..." lines.
    if (lines.length > 1 && lines[0].endsWith(":") && lines.slice(1).every((line) => line.startsWith("- "))) {
      return { kind: "section", heading: lines[0].slice(0, -1), items: lines.slice(1).map((line) => line.slice(2)) };
    }
    return { kind: "text", text: chunk };
  });
}

export const TOOL_NAMES: Record<string, string> = {
  summary: "Summary",
  citations: "Citation style",
  add_doi: "Add paper",
  rephrase: "Refine question",
  export: "Export",
  follow_up: "Follow-up",
};

export interface KeyPoint {
  text: string;
  label: string;
}

/** The summarizer's "- point [S2]" lines as text and sentence label, the label being the evidence in the abstract. */
export function keyPoints(text: string | null | undefined): KeyPoint[] {
  if (!text) return [];
  return text
    .split("\n")
    .map((line) => line.replace(/^\s*-\s*/, "").trim())
    .filter(Boolean)
    .map((line) => {
      const match = line.match(/^(.*?)\s*\[(S\d+)\]$/);
      return match ? { text: match[1], label: match[2] } : { text: line, label: "" };
    });
}
