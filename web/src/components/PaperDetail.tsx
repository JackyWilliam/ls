import { useState } from "react";
import type { Paper } from "../api/types";
import { abstractSentences, pad } from "../format";
import { NotReturned } from "./NotReturned";

const AUTHORS_SHOWN = 8;

export function PaperDetail({ paper }: { paper: Paper | null }) {
  const [allAuthors, setAllAuthors] = useState(false);
  if (!paper) {
    return (
      <aside className="detail detail-empty" aria-label="Selected paper">
        <p>Pick a paper from the list to read its abstract here.</p>
      </aside>
    );
  }
  const authors = paper.authors ?? [];
  const shown = allAuthors ? authors : authors.slice(0, AUTHORS_SHOWN);
  const sentences = abstractSentences(paper);

  return (
    <aside className="detail" aria-label="Selected paper" key={paper.position}>
      <p className="detail-kicker mono">
        No. {pad(paper.position)}
        {paper.recommended && " · recommended to you"}
        {paper.weaker && " · weaker match"}
      </p>
      <h2 className="detail-title">{paper.title}</h2>
      <p className="detail-authors">
        {authors.length === 0 ? "Authors not given" : shown.join(", ")}
        {authors.length > AUTHORS_SHOWN && (
          <button type="button" className="link-button" onClick={() => setAllAuthors(!allAuthors)}>
            {allAuthors ? " show fewer" : ` and ${authors.length - AUTHORS_SHOWN} more`}
          </button>
        )}
      </p>
      <dl className="detail-facts mono">
        <div><dt>Year</dt><dd>{paper.year || "—"}</dd></div>
        <div><dt>arXiv</dt><dd><a href={paper.link} target="_blank" rel="noreferrer">{paper.arxiv_id ?? paper.link} ↗</a></dd></div>
        {paper.doi && <div><dt>DOI</dt><dd><a href={`https://doi.org/${paper.doi}`} target="_blank" rel="noreferrer">{paper.doi}</a></dd></div>}
      </dl>
      {paper.reason && (
        <p className="detail-reason">
          <span className="reason-label">{paper.weaker ? "Weaker match" : "Why it fits"}</span> {paper.reason}
        </p>
      )}

      <h3 className="section-title">Abstract</h3>
      <ol className="abstract">
        {sentences.map((sentence, index) => (
          <li key={index}>
            <span className="sentence-label mono">{sentence.label}</span>
            <span>{sentence.text}</span>
          </li>
        ))}
      </ol>

      <h3 className="section-title">What the command line also shows</h3>
      <div className="slips">
        <NotReturned what="Why read it · evidence from the abstract"
                     note="explain() runs inside describe() in main.py; its text and quote are printed only." />
        <NotReturned what="Key points"
                     note="summarize() runs inside describe(); the three cited points are printed only." />
        <NotReturned what="Task · Data · Method · Results"
                     note="extract() runs inside describe(); the four details are printed only." />
      </div>
    </aside>
  );
}
