import { useEffect, useState } from "react";
import type { Paper } from "../api/types";
import { abstractSentences, keyPoints } from "../format";
import { Close, External } from "./Icons";

const AUTHORS_SHOWN = 8;
const DETAIL_NAMES = { task: "Task", data: "Data", method: "Method", results: "Results" } as const;

/** True when an abstract sentence is the quote a tool gave as evidence (tools copy sentences word for word). */
function isQuoted(sentence: string, quote: string | null | undefined): boolean {
  if (!quote) return false;
  const clean = (text: string) => text.replace(/\s+/g, " ").trim().toLowerCase();
  return clean(sentence) === clean(quote) || clean(sentence).includes(clean(quote));
}

export function PaperPanel({ paper, onClose }: { paper: Paper; onClose(): void }) {
  const [allAuthors, setAllAuthors] = useState(false);
  const authors = paper.authors ?? [];
  const shown = allAuthors ? authors : authors.slice(0, AUTHORS_SHOWN);
  const description = paper.description;
  const points = keyPoints(description?.key_points);
  const details = description?.details ?? null;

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

          {!description ? (
            <p className="quiet">
              This paper was added in the chat, so LitScout did not describe it; the command line does not either.
            </p>
          ) : (
            <>
              <h3 className="panel-heading">Why read it</h3>
              {description.explanation ? (
                <>
                  <p className="panel-text">{description.explanation}</p>
                  {description.quote && <blockquote className="evidence">{description.quote}</blockquote>}
                </>
              ) : (
                <p className="quiet">The explainer gave no usable answer for this paper.</p>
              )}

              <h3 className="panel-heading">Key points</h3>
              {points.length > 0 ? (
                <ul className="points">
                  {points.map((point, index) => (
                    <li key={index}>
                      <span>{point.text}</span>
                      {point.label && <span className="sentence-label">{point.label}</span>}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="quiet">The summarizer gave no usable answer for this paper.</p>
              )}

              <h3 className="panel-heading">Task, data, method and results</h3>
              {details ? (
                <dl className="details">
                  {(Object.keys(DETAIL_NAMES) as (keyof typeof DETAIL_NAMES)[])
                    .filter((key) => details[key])
                    .map((key) => (
                      <div key={key}>
                        <dt>{DETAIL_NAMES[key]}</dt>
                        <dd>{details[key]!.value}</dd>
                      </div>
                    ))}
                </dl>
              ) : (
                <p className="quiet">The detail tool gave no usable answer for this paper.</p>
              )}
            </>
          )}

          <h3 className="panel-heading">Abstract</h3>
          <ol className="abstract">
            {abstractSentences(paper).map((sentence, index) => (
              <li key={index} className={isQuoted(sentence.text, description?.quote) ? "quoted" : ""}>
                {sentence.label && <span className="sentence-label">{sentence.label}</span>}
                <span>{sentence.text}</span>
              </li>
            ))}
          </ol>
          {description?.quote && <p className="quiet">The highlighted sentence is the evidence quoted above.</p>}
        </div>
      </aside>
    </>
  );
}
