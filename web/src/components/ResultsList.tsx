import type { Paper, Session } from "../api/types";
import { authorsShort, pad, paperKey } from "../format";
import { NotReturned } from "./NotReturned";

export function ResultsHeader({ session }: { session: Session }) {
  const recommended = session.papers.filter((paper) => paper.recommended).length;
  const weaker = session.papers.filter((paper) => paper.weaker).length;
  return (
    <header className="results-header">
      <p className="eyebrow">Research question</p>
      <h1 className="results-question">{session.question}</h1>
      <p className="results-spoken">
        <span className="mono label">You asked</span> {session.spoken}
      </p>
      <p className="results-meta mono">
        {session.papers.length} ranked
        {recommended > 0 && ` · ${recommended} recommended to you`}
        {weaker > 0 && ` · ${weaker} weaker`}
        {session.mode && ` · run with mode "${session.mode}"`}
      </p>
    </header>
  );
}

export function Recommended({ entries }: { entries: string[] }) {
  if (entries.length === 0) return null;
  return (
    <section className="recommended" aria-label="Papers recommended to you">
      <h2 className="section-title">Papers recommended to you</h2>
      <ul className="entries">
        {entries.map((entry) => <li key={entry} className="mono">{entry}</li>)}
      </ul>
      <NotReturned
        what="Check result for each paper"
        note="main.py prints whether each one is real and fits, real but left out (and why), or broken. It does not return those reports. A paper that fits shows in the ranking with “Recommended to you”."
      />
    </section>
  );
}

interface ListProps {
  papers: Paper[];
  selected: number | null;
  onSelect(position: number): void;
  ticked: string[];
  onTick(key: string): void;
  disabled: boolean;
}

export function ResultsList({ papers, selected, onSelect, ticked, onTick, disabled }: ListProps) {
  return (
    <ol className="papers" aria-label="Ranked papers, best match first">
      {papers.map((paper, index) => {
        const key = paperKey(paper);
        const isSelected = paper.position === selected;
        return (
          <li
            key={`${key}-${paper.position}`}
            className={`card ${isSelected ? "card-selected" : ""} ${paper.weaker ? "card-weaker" : ""}`}
            style={{ animationDelay: `${index * 55}ms` }}
          >
            <span className="card-number" aria-hidden="true">{pad(paper.position)}</span>
            <div className="card-body">
              <button type="button" className="card-title" onClick={() => onSelect(paper.position)}
                      aria-current={isSelected}>
                <span className="sr-only">Number {paper.position}: </span>{paper.title}
              </button>
              <p className="card-byline mono">
                {authorsShort(paper.authors)}{paper.year && ` · ${paper.year}`}
              </p>
              {(paper.recommended || paper.weaker) && (
                <p className="badges">
                  {paper.recommended && <span className="badge badge-recommended">Recommended to you</span>}
                  {paper.weaker && <span className="badge badge-weaker">Weaker match</span>}
                </p>
              )}
              {paper.reason && (
                <p className="card-reason">
                  <span className="reason-label">{paper.weaker ? "Weaker match" : "Why it fits"}</span> {paper.reason}
                </p>
              )}
              <div className="card-foot">
                <a href={paper.link} target="_blank" rel="noreferrer" className="card-link mono">
                  arXiv {paper.arxiv_id ?? ""} ↗
                </a>
                <label className="tick">
                  <input type="checkbox" checked={ticked.includes(key)} disabled={disabled}
                         onChange={() => onTick(key)} />
                  Compare
                </label>
              </div>
            </div>
          </li>
        );
      })}
    </ol>
  );
}
