import type { Paper } from "../api/types";
import { byline, paperKey } from "../format";
import { Check, External } from "./Icons";

interface Props {
  paper: Paper;
  index: number;
  open: boolean;
  ticked: boolean;
  disabled: boolean;
  onOpen(): void;
  onTick(key: string): void;
}

export function PaperCard({ paper, index, open, ticked, disabled, onOpen, onTick }: Props) {
  const key = paperKey(paper);
  return (
    <li className={`paper ${open ? "paper-open" : ""}`} style={{ animationDelay: `${index * 40}ms` }}>
      <button type="button" className="paper-main" onClick={onOpen} aria-expanded={open}>
        <span className="paper-rank" aria-label={`Rank ${paper.position}`}>{paper.position}</span>
        <span className="paper-text">
          <span className="paper-title">{paper.title}</span>
          <span className="paper-byline">{byline(paper)}</span>
          {(paper.recommended || paper.weaker) && (
            <span className="tags">
              {paper.recommended && <span className="tag tag-blue">Recommended to you</span>}
              {paper.weaker && <span className="tag">Weaker match</span>}
            </span>
          )}
          {paper.reason && (
            <span className="paper-reason">
              <strong>{paper.weaker ? "Weaker match:" : "Why it fits:"}</strong> {paper.reason}
            </span>
          )}
        </span>
      </button>
      <div className="paper-foot">
        <a href={paper.link} target="_blank" rel="noreferrer" className="paper-link">
          arXiv {paper.arxiv_id ?? ""} <External />
        </a>
        <button
          type="button"
          className={`toggle ${ticked ? "toggle-on" : ""}`}
          aria-pressed={ticked}
          disabled={disabled}
          onClick={() => onTick(key)}
        >
          {ticked && <Check />} Compare
        </button>
      </div>
    </li>
  );
}
