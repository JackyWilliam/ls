import type { Paper } from "./api/types";

export function authorsShort(authors: string[] | undefined): string {
  if (!authors || authors.length === 0) return "Authors not given";
  if (authors.length <= 3) return authors.join(", ");
  return `${authors[0]} et al.`;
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

export function pad(position: number): string {
  return String(position).padStart(2, "0");
}

export function elapsed(seconds: number): string {
  const minutes = Math.floor(seconds / 60);
  return `${minutes}:${String(seconds % 60).padStart(2, "0")}`;
}
