import { useEffect, useState } from "react";
import type { Paper, Phase, ResearchBody, Session, Turn } from "../api/types";
import { elapsed, paperKey, replyBlocks, TOOL_NAMES } from "../format";
import { NotReturned } from "./NotReturned";
import { PaperCard } from "./PaperCard";

export interface Pending {
  message: string;
  tool?: string;
}

export interface ChatFailure {
  message: string;
  error: string;
}

// The steps main.answer_request goes through, in order. The backend does not report which one it is on,
// so they are listed as what happens, not ticked off as progress.
const SEARCH_STEPS = [
  "Take the filler words out of the question",
  "Split the question into parts and build arXiv search queries",
  "Check the papers recommended to you",
  "Search arXiv",
  "Screen each abstract against the question",
  "Rank the papers that fit",
  "Describe each ranked paper from its own abstract",
];

function Avatar() {
  return <span className="avatar" aria-hidden="true">L</span>;
}

function UserMessage({ text, papers }: { text: string; papers?: string[] }) {
  return (
    <div className="msg msg-user">
      <div className="bubble">{text}</div>
      {papers && papers.length > 0 && (
        <div className="bubble-papers" aria-label="Papers recommended to you">
          {papers.map((paper) => <span key={paper} className="chip mono">{paper}</span>)}
        </div>
      )}
    </div>
  );
}

function ReplyText({ text }: { text: string }) {
  return (
    <div className="reply-text">
      {replyBlocks(text).map((block, index) => {
        if (block.kind === "list") {
          return <ul key={index}>{block.items.map((item, i) => <li key={i}>{item}</li>)}</ul>;
        }
        if (block.kind === "references") {
          return (
            <div key={index} className="refs">
              <p className="refs-heading">{block.heading}</p>
              {block.items.map((item, i) => <p key={i} className="ref">{item}</p>)}
            </div>
          );
        }
        return <p key={index}>{block.text}</p>;
      })}
    </div>
  );
}

function TurnView({ turn }: { turn: Turn }) {
  if (turn.role === "user") return <UserMessage text={turn.text} />;
  return (
    <div className="msg msg-bot">
      <Avatar />
      <div className="msg-body">
        {TOOL_NAMES[turn.tool] && <span className="tool-label">{TOOL_NAMES[turn.tool]}</span>}
        <ReplyText text={turn.text} />
      </div>
    </div>
  );
}

function Searching({ startedAt }: { startedAt: number | null }) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);
  const seconds = startedAt ? Math.max(0, Math.floor((now - startedAt) / 1000)) : null;
  return (
    <div className="searching" aria-live="polite" aria-busy="true">
      <p className="shimmer">Searching arXiv and reading abstracts</p>
      {seconds !== null && <span className="timer">{elapsed(seconds)}</span>}
      <p className="muted">
        {seconds === null
          ? "A search started before this page was opened. Reload the page when it is done."
          : "This takes a few minutes, about four on a laptop. LitScout does not report which step it is on."}
      </p>
      <details className="steps">
        <summary>What LitScout does</summary>
        <ol>{SEARCH_STEPS.map((step) => <li key={step}>{step}</li>)}</ol>
      </details>
    </div>
  );
}

function Results({ session, openPaper, ticked, busy, onOpen, onTick }: {
  session: Session; openPaper: string | null; ticked: string[]; busy: boolean;
  onOpen(paper: Paper): void; onTick(key: string): void;
}) {
  const recommended = session.papers.filter((paper) => paper.recommended).length;
  const weaker = session.papers.filter((paper) => paper.weaker).length;
  return (
    <>
      <p className="eyebrow">Research question</p>
      <h2 className="research-question">{session.question}</h2>
      <div className="stats">
        <span className="chip">{session.papers.length} papers, best match first</span>
        {recommended > 0 && <span className="chip">{recommended} recommended to you</span>}
        {weaker > 0 && <span className="chip">{weaker} weaker {weaker === 1 ? "match" : "matches"}</span>}
        {session.mode && <span className="chip">Mode: {session.mode}</span>}
      </div>

      {session.entries.length > 0 && (
        <div className="card-soft">
          <p className="card-soft-title">Papers recommended to you</p>
          <ul className="entries">{session.entries.map((entry) => <li key={entry} className="mono">{entry}</li>)}</ul>
          <NotReturned
            what="Check result for each paper"
            note="main.py prints whether each one is real and fits, real but left out (and why), or broken, but does not return it. A paper that fits shows below as Recommended to you."
          />
        </div>
      )}

      {session.mode === "compare" && (
        <NotReturned
          what="Comparison of the selected papers"
          note="main.py prints the cross-paper analysis but does not return it. When the new ranking no longer holds two of the selected papers, it prints that instead."
        />
      )}

      <ol className="papers">
        {session.papers.map((paper, index) => (
          <PaperCard
            key={`${paperKey(paper)}-${paper.position}`}
            paper={paper}
            index={index}
            open={paperKey(paper) === openPaper}
            ticked={ticked.includes(paperKey(paper))}
            disabled={busy}
            onOpen={() => onOpen(paper)}
            onTick={onTick}
          />
        ))}
      </ol>
    </>
  );
}

interface Props {
  phase: Phase;
  request: ResearchBody | null;
  session: Session | null;
  error: string | null;
  startedAt: number | null;
  pending: Pending | null;
  failure: ChatFailure | null;
  openPaper: string | null;
  ticked: string[];
  busy: boolean;
  restoredBusy: boolean;
  onOpen(paper: Paper): void;
  onTick(key: string): void;
  onRetry(): void;
  onEdit(): void;
}

export function Conversation(props: Props) {
  const { phase, request, session, error, startedAt, pending, failure } = props;
  const asked = session?.spoken ?? request?.question;
  const askedPapers = session ? session.entries : request?.papers;

  return (
    <section className="conversation" aria-label="Research conversation">
      {asked && <UserMessage text={asked} papers={askedPapers} />}

      <div className="msg msg-bot">
        <Avatar />
        <div className="msg-body">
          {phase === "searching" && <Searching startedAt={startedAt} />}
          {phase === "error" && (
            <div className="failed" role="alert">
              <p className="failed-title">The search did not finish.</p>
              <p>{error}</p>
              <div className="row">
                {request && <button type="button" className="button-blue" onClick={props.onRetry}>Try again</button>}
                <button type="button" className="button-grey" onClick={props.onEdit}>Edit question</button>
              </div>
            </div>
          )}
          {phase === "empty" && session && (
            <>
              <p className="eyebrow">Research question</p>
              <h2 className="research-question">{session.question}</h2>
              <p>No papers were found on arXiv for this question.</p>
              <p className="muted">Try wording it differently, or name the field it belongs to.</p>
            </>
          )}
          {phase === "results" && session && (
            <Results session={session} openPaper={props.openPaper} ticked={props.ticked} busy={props.busy}
                     onOpen={props.onOpen} onTick={props.onTick} />
          )}
        </div>
      </div>

      {(phase === "results" || phase === "empty") && session?.thread.map((turn, index) => <TurnView key={index} turn={turn} />)}

      {props.restoredBusy && !pending && (
        <p className="note" aria-live="polite">
          LitScout is still working on a request sent before this page was opened. Reload the page when it is done.
        </p>
      )}

      {pending && (
        <>
          <UserMessage text={pending.message} />
          <div className="msg msg-bot">
            <Avatar />
            <div className="msg-body"><span className="typing" aria-label="LitScout is working"><i /><i /><i /></span></div>
          </div>
        </>
      )}
      {failure && !pending && (
        <>
          <UserMessage text={failure.message} />
          <div className="msg msg-bot">
            <Avatar />
            <div className="msg-body failed" role="alert"><p>{failure.error}</p></div>
          </div>
        </>
      )}
    </section>
  );
}
