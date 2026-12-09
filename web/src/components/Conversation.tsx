import { useEffect, useState } from "react";
import type { Analysis, ChatBody, Paper, Phase, Report, ResearchBody, Session, Turn } from "../api/types";
import { elapsed, paperKey, TOOL_NAMES } from "../format";
import { PaperCard } from "./PaperCard";
import { CopyButton } from "./CopyButton";
import { ReplyText } from "./ReplyText";
import { SummaryCard } from "./SummaryCard";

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

// A summary the tools could use: it ends with its reference list. An error reply has none.
const HAS_REFERENCES = /(^|\n)(References|Works Cited|Bibliography) \(/;

type Item =
  | { kind: "user"; text: string }
  | { kind: "reply"; tool: string; text: string; addAnyway?: string }
  | { kind: "summary"; text: string; latest: boolean }
  | { kind: "note"; text: string };

/**
 * Lays the chat out as the researcher would read it. The chat tools keep one current summary: a citation
 * style change rewrites it and export saves it, so those turns update the summary card and leave a short
 * note instead of repeating the whole summary. Every turn the server keeps is still shown in some form.
 */
function layout(thread: Turn[], summaryActive: boolean): Item[] {
  const items: Item[] = [];
  let summary: Extract<Item, { kind: "summary" }> | null = null;
  for (let index = 0; index < thread.length; index += 2) {
    const asked = thread[index];
    const answer = thread[index + 1];
    if (!answer) {
      items.push({ kind: "user", text: asked.text });
      continue;
    }
    const isSummary = HAS_REFERENCES.test(answer.text);
    if (answer.tool === "citations" && isSummary && summary) {
      summary.text = answer.text;
      const style = asked.text.match(/\b(APA|MLA|Chicago)\b/i)?.[1];
      items.push({ kind: "note", text: style ? `Citations in the summary switched to ${style}.` : `Citation style changed ("${asked.text}").` });
    } else if ((answer.tool === "summary" || answer.tool === "citations") && isSummary) {
      summary = { kind: "summary", text: answer.text, latest: false };
      items.push({ kind: "user", text: asked.text }, summary);
    } else if (answer.tool === "export" && !answer.text.startsWith("Sorry")) {
      items.push({ kind: "note", text: answer.text });
    } else {
      // add_doi says why a paper does not fit and leaves it out; the researcher may still want it, so the
      // newest such reply offers to send the same message again with add_anyway.
      const offer = answer.tool === "add_doi" && answer.text.includes("does not seem to fit your question")
        && index + 2 >= thread.length;
      items.push({ kind: "user", text: asked.text },
                 { kind: "reply", tool: answer.tool, text: answer.text, addAnyway: offer ? asked.text : undefined });
    }
  }
  // Only the summary the server still holds can change style or be exported. A new search (refine, or a
  // follow-up that searches again) clears it, so an older card must not act on a summary that is gone.
  if (summary && summaryActive) summary.latest = true;
  return items;
}

function ItemView({ item, session, busy, onChat }: {
  item: Item; session: Session; busy: boolean; onChat(body: ChatBody): void;
}) {
  if (item.kind === "user") return <UserMessage text={item.text} />;
  if (item.kind === "note") return <p className="note-line">{item.text}</p>;
  return (
    <div className="msg msg-bot">
      <Avatar />
      <div className="msg-body">
        {item.kind === "summary" ? (
          <SummaryCard text={item.text} style={session.style} latest={item.latest} busy={busy} onChat={onChat} />
        ) : (
          <>
            {(item.tool === "follow_up" && item.text.startsWith("Compared papers:")) ? (
              <span className="tool-label">Comparison</span>
            ) : TOOL_NAMES[item.tool] && <span className="tool-label">{TOOL_NAMES[item.tool]}</span>}
            <ReplyText text={item.text} />
            <div className="reply-actions">
              {item.addAnyway && (
                <button type="button" className="pill pill-small" disabled={busy}
                        onClick={() => onChat({ message: item.addAnyway!, tool: "add_doi", add_anyway: true })}>
                  Add it anyway
                </button>
              )}
              <CopyButton text={item.text} />
            </div>
          </>
        )}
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

const REPORT_TAGS: Record<Report["status"], { label: string; tone: string }> = {
  fits: { label: "In the ranking", tone: "tag-blue" },
  unfit: { label: "Real paper, left out", tone: "" },
  broken: { label: "Broken DOI", tone: "tag-red" },
  unchecked: { label: "Not checked", tone: "tag-amber" },
};

/** The PAPERS RECOMMENDED TO YOU part of the command line, one row per paper the researcher gave. */
function Reports({ reports, papers, onOpen }: { reports: Report[]; papers: Paper[]; onOpen(paper: Paper): void }) {
  return (
    <div className="card-soft">
      <p className="card-soft-title">Papers recommended to you</p>
      <ul className="reports">
        {reports.map((report, index) => {
          const ranked = report.position ? papers[report.position - 1] : undefined;
          return (
            <li key={`${report.given}-${index}`}>
              <div className="report-head">
                <span className="mono report-given">{report.given}</span>
                <span className={`tag ${REPORT_TAGS[report.status].tone}`}>{REPORT_TAGS[report.status].label}</span>
              </div>
              {report.title && (
                <p className="report-text">
                  Real paper: {report.link ? <a href={report.link} target="_blank" rel="noreferrer">{report.title}</a> : report.title}.
                </p>
              )}
              {report.note && <p className="report-text">{report.note}</p>}
              {report.status === "fits" && report.position && (
                <p className="report-text">
                  It fits your question, so it is{" "}
                  {ranked ? (
                    <button type="button" className="text-button inline" onClick={() => onOpen(ranked)}>
                      number {report.position} in the ranking
                    </button>
                  ) : `number ${report.position} in the ranking`}.
                </p>
              )}
              {report.status === "unfit" && (
                <p className="report-text">It does not fit your question, so it is left out. {report.reason}</p>
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

/** The comparison or synthesis printed after the ranking. P1, P2 ... are the selected papers, in the order sent. */
function AnalysisCard({ analysis, papers, selected }: { analysis: Analysis; papers: Paper[]; selected?: string[] }) {
  const title = analysis.heading === "MULTI-PAPER SYNTHESIS" ? "Synthesis of the selected papers" : "Comparison of the selected papers";
  const legend = (selected ?? [])
    .map((key) => papers.find((paper) => paper.doi === key || paper.arxiv_id === key || paper.title === key))
    .filter((paper): paper is Paper => paper !== undefined);
  return (
    <div className="card-soft analysis">
      <p className="card-soft-title">{title}</p>
      {analysis.text ? (
        <>
          <ReplyText text={analysis.text} />
          {legend.length > 0 && (
            <ul className="legend">
              {legend.map((paper, index) => (
                <li key={paper.position}><span className="sentence-label">P{index + 1}</span>{paper.title}</li>
              ))}
            </ul>
          )}
          <div className="reply-actions"><CopyButton text={analysis.text} /></div>
        </>
      ) : (
        <p className="quiet">{analysis.error}</p>
      )}
    </div>
  );
}

function Results({ session, openPaper, ticked, busy, selected, onOpen, onTick }: {
  session: Session; openPaper: string | null; ticked: string[]; busy: boolean; selected?: string[];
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

      {session.arxiv_complete === false && (
        <p className="card-soft quiet-card">
          arXiv stopped answering during the search, so this list comes from fewer searches than planned.
        </p>
      )}

      {session.reports.length > 0 ? (
        <Reports reports={session.reports} papers={session.papers} onOpen={onOpen} />
      ) : session.entries.length > 0 && (
        <div className="card-soft">
          <p className="card-soft-title">Papers recommended to you</p>
          <ul className="entries">{session.entries.map((entry) => <li key={entry} className="mono">{entry}</li>)}</ul>
        </div>
      )}

      {session.analysis && <AnalysisCard analysis={session.analysis} papers={session.papers} selected={selected} />}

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
  onChat(body: ChatBody): void;
  onCheckAgain(): void;
  onOpen(paper: Paper): void;
  onTick(key: string): void;
  onRetry(): void;
  onEdit(): void;
}

export function Conversation(props: Props) {
  const { phase, request, session, error, startedAt, pending, failure } = props;
  const asked = session?.spoken ?? request?.question;
  // The papers given with the question: the ones the search checked. DOIs added later in the chat are not.
  const askedPapers = session ? session.reports.map((report) => report.given) : request?.papers;

  return (
    <section className="conversation" aria-label="Research conversation">
      {asked && <UserMessage text={asked} papers={askedPapers} />}

      <div className="msg msg-bot">
        <Avatar />
        <div className="msg-body">
          {phase === "searching" && <Searching startedAt={startedAt} />}
          {phase === "error" && (
            <div className="failed" role="alert">
              <p className="failed-title">{request ? "The search did not finish." : "Something went wrong."}</p>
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
                     selected={request?.selected_papers} onOpen={props.onOpen} onTick={props.onTick} />
          )}
        </div>
      </div>

      {(phase === "results" || phase === "empty") && session && layout(session.thread, session.summary !== null).map((item, index) => (
        <ItemView key={index} item={item} session={session} busy={props.busy} onChat={props.onChat} />
      ))}

      {props.restoredBusy && !pending && (
        <p className="note" aria-live="polite">
          LitScout is still working on a request sent before this page was opened.{" "}
          <button type="button" className="text-button inline" onClick={props.onCheckAgain}>Check again</button>
        </p>
      )}

      {pending && (
        <>
          <UserMessage text={pending.message} />
          <div className="msg msg-bot">
            <Avatar />
            <div className="msg-body">
              <span className="typing" aria-label="LitScout is working"><i /><i /><i /></span>
              {pending.tool === "rephrase" && (
                <p className="quiet">LitScout is searching arXiv again with the new question. This takes a few minutes.</p>
              )}
            </div>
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
