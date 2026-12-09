import { useEffect, useRef, useState } from "react";
import type { ChatBody, CitationStyle, Session, Turn } from "../api/types";
import { NotReturned } from "./NotReturned";

const STYLES: CitationStyle[] = ["APA", "MLA", "Chicago"];

export interface Pending {
  message: string;
  tool?: string;
}

export interface ChatFailure {
  message: string;
  error: string;
}

interface Props {
  session: Session;
  pending: Pending | null;
  failure: ChatFailure | null;
  busy: boolean;
  ticked: string[];
  onChat(body: ChatBody): void;
  onCompare(): void;
}

function TurnView({ turn }: { turn: Turn }) {
  if (turn.role === "user") {
    return <li className="turn turn-user"><span className="mono prompt">›</span> {turn.text}</li>;
  }
  return (
    <li className="turn turn-reply">
      <span className="turn-tool mono">{turn.tool === "none" ? "LitScout" : turn.tool.replace("_", " ")}</span>
      {turn.text.split(/\n{2,}/).map((block, index) => (
        <p key={index} className={/^(References|Works Cited|Bibliography) \(/.test(block) ? "refs" : ""}>{block}</p>
      ))}
    </li>
  );
}

export function ContinuePanel({ session, pending, failure, busy, ticked, onChat, onCompare }: Props) {
  const [freeText, setFreeText] = useState("");
  const [refine, setRefine] = useState("");
  const [doi, setDoi] = useState("");
  const [length, setLength] = useState(session.length);
  const threadEnd = useRef<HTMLLIElement>(null);

  useEffect(() => {
    threadEnd.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [session.thread.length, pending, failure]);

  const lengthOk = Number.isInteger(length) && length >= 20 && length <= 2000;

  return (
    <section className="continue" aria-label="Continue research">
      <h2 className="continue-title">Continue research</h2>
      <div className="continue-grid">
        <div className="thread-column">
          <ol className="thread" aria-live="polite">
            {session.thread.length === 0 && !pending && (
              <li className="thread-empty">
                Ask for a summary, refine the question, add a paper or change the citation style. Replies appear here.
              </li>
            )}
            {session.thread.map((turn, index) => <TurnView key={index} turn={turn} />)}
            {pending && (
              <>
                <li className="turn turn-user"><span className="mono prompt">›</span> {pending.message}</li>
                <li className="turn turn-pending"><span className="dots" aria-hidden="true" /> LitScout is working…</li>
              </>
            )}
            {failure && !pending && (
              <>
                <li className="turn turn-user turn-failed"><span className="mono prompt">›</span> {failure.message}</li>
                <li className="turn turn-error" role="alert">{failure.error}</li>
              </>
            )}
            <li ref={threadEnd} aria-hidden="true" className="thread-end" />
          </ol>
          <form
            className="composer"
            onSubmit={(event) => {
              event.preventDefault();
              if (busy || !freeText.trim()) return;
              onChat({ message: freeText.trim() });
              setFreeText("");
            }}
          >
            <label className="sr-only" htmlFor="free-text">Message to LitScout</label>
            <input id="free-text" value={freeText} disabled={busy} onChange={(event) => setFreeText(event.target.value)}
                   placeholder="Ask LitScout… e.g. “what about rain?” or “make it shorter”" />
            <button type="submit" className="primary" disabled={busy || !freeText.trim()}>Send</button>
          </form>
        </div>

        <div className="tools">
          <form className="tool" onSubmit={(event) => {
            event.preventDefault();
            if (busy || !refine.trim()) return;
            onChat({ message: refine.trim(), tool: "rephrase" });
            setRefine("");
          }}>
            <h3>Refine the question</h3>
            <p className="tool-note">Adds your words to the question and runs the whole search again.</p>
            <div className="tool-row">
              <input value={refine} disabled={busy} onChange={(event) => setRefine(event.target.value)}
                     placeholder="what about rain" aria-label="Addition to the question" />
              <button type="submit" disabled={busy || !refine.trim()}>Search again</button>
            </div>
          </form>

          <form className="tool" onSubmit={(event) => {
            event.preventDefault();
            if (busy || !doi.trim()) return;
            onChat({ message: `add ${doi.trim()}`, tool: "add_doi" });
            setDoi("");
          }}>
            <h3>Add a paper</h3>
            <p className="tool-note">Checks it on arXiv and adds it if it fits the question.</p>
            <div className="tool-row">
              <input value={doi} disabled={busy} className="mono" onChange={(event) => setDoi(event.target.value)}
                     placeholder="10.48550/arXiv.1706.03762" aria-label="DOI, arXiv ID or link" />
              <button type="submit" disabled={busy || !doi.trim()}>Add</button>
            </div>
          </form>

          <form className="tool" onSubmit={(event) => {
            event.preventDefault();
            if (busy || !lengthOk) return;
            onChat({ message: `summarize the papers in ${length} words`, tool: "summary", length });
          }}>
            <h3>Summary</h3>
            <p className="tool-note">Answers the question from the ranked papers only, with citations.</p>
            <div className="tool-row">
              <input type="number" min={20} max={2000} step={10} value={Number.isNaN(length) ? "" : length}
                     disabled={busy} aria-label="Length in words" className="mono narrow"
                     onChange={(event) => setLength(event.target.valueAsNumber)} />
              <span className="unit">words</span>
              <button type="submit" disabled={busy || !lengthOk}>Write summary</button>
            </div>
          </form>

          <div className="tool">
            <h3>Citation style</h3>
            <div className="segmented" role="radiogroup" aria-label="Citation style">
              {STYLES.map((style) => (
                <button key={style} type="button" role="radio" aria-checked={session.style === style}
                        className={session.style === style ? "on" : ""} disabled={busy}
                        onClick={() => onChat({ message: `use ${style}`, tool: "citations", style })}>
                  {style}
                </button>
              ))}
            </div>
            <p className="tool-note">Rewrites the summary’s citations and reference list. Makes a summary first if there is none.</p>
          </div>

          <div className="tool">
            <h3>Export</h3>
            <p className="tool-note">Saves the summary with its references as a text file on the computer running LitScout.</p>
            <button type="button" disabled={busy} onClick={() => onChat({ message: "export the summary", tool: "export" })}>
              Save summary.txt
            </button>
          </div>

          <div className="tool tool-compare">
            <h3>Compare papers</h3>
            <p className="tool-note">
              Tick two or more papers. This runs the whole search again (about a minute) with mode “compare”,
              then replaces these results.
            </p>
            <button type="button" disabled={busy || ticked.length < 2} onClick={onCompare}>
              Compare {ticked.length || ""} selected
            </button>
          </div>
        </div>
      </div>

      {session.mode === "compare" && (
        <NotReturned
          what="Comparison of the selected papers"
          note="main.py prints the cross-paper analysis (shared findings, differences, methods, gaps) but does not return it."
        />
      )}
    </section>
  );
}
