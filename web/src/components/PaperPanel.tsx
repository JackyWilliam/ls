import { useEffect, useState } from "react";
import type { Paper } from "../api/types";
import { abstractSentences } from "../format";
import { Close, External } from "./Icons";
import { NotReturned } from "./NotReturned";

const AUTHORS_SHOWN = 8;

export function PaperPanel({ paper, onClose }: { paper: Paper; onClose(): void }) {
  const [allAuthors, setAllAuthors] = useState(false);
  const authors = paper.authors ?? [];
  const shown = allAuthors ? authors : authors.slice(0, AUTHORS_SHOWN);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <>
      <div className="scrim" onClick={onClose} aria-hidden="true" />
      <aside className="panel" aria-label="Paper details">
        <div className="panel-top">
          <span className="panel-kicker">Paper {paper.position}</span>
          <button type="button" className="icon-button" onClick={onClose} aria-label="Close paper details">
            <Close />
          </button>
        </div>
        <div className="panel-body">
          {(paper.recommended || paper.weaker) && (
            <p className="tags">
              {paper.recommended && <span className="tag tag-blue">Recommended to you</span>}
              {paper.weaker && <span className="tag">Weaker match</span>}
            </p>
          )}
          <h2 className="panel-title">{paper.title}</h2>
          <p className="panel-authors">
            {authors.length === 0 ? "Authors not given" : shown.join(", ")}
            {authors.length > AUTHORS_SHOWN && (
              <button type="button" className="text-button" onClick={() => setAllAuthors(!allAuthors)}>
                {allAuthors ? "Show fewer" : `and ${authors.length - AUTHORS_SHOWN} more`}
              </button>
            )}
          </p>

          <dl className="facts">
            <div><dt>Year</dt><dd>{paper.year || "Not given"}</dd></div>
            <div>
              <dt>arXiv</dt>
              <dd><a href={paper.link} target="_blank" rel="noreferrer">{paper.arxiv_id ?? paper.link} <External /></a></dd>
            </div>
            {paper.doi && (
              <div>
                <dt>DOI</dt>
                <dd><a href={`https://doi.org/${paper.doi}`} target="_blank" rel="noreferrer">{paper.doi}</a></dd>
              </div>
            )}
          </dl>

          {paper.reason && (
            <div className="callout">
              <strong>{paper.weaker ? "Weaker match" : "Why it fits"}</strong>
              <p>{paper.reason}</p>
            </div>
          )}

          <h3 className="panel-heading">Abstract</h3>
          <ol className="abstract">
            {abstractSentences(paper).map((sentence, index) => (
              <li key={index}>
                {sentence.label && <span className="sentence-label">{sentence.label}</span>}
                <span>{sentence.text}</span>
              </li>
            ))}
          </ol>

          <h3 className="panel-heading">Also shown in the command line</h3>
          <div className="gaps">
            <NotReturned what="Why read it, with evidence from the abstract"
                         note="explain() runs inside describe() in main.py. Its text and quote are only printed." />
            <NotReturned what="Key points"
                         note="summarize() runs inside describe(). The three cited points are only printed." />
            <NotReturned what="Task, data, method and results"
                         note="extract() runs inside describe(). The four details are only printed." />
          </div>
        </div>
      </aside>
    </>
  );
}
