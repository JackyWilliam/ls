import { useEffect, useRef, useState } from "react";
import type { ChatBody, CitationStyle, Session } from "../api/types";
import { ArrowUp, Close } from "./Icons";

const STYLES: CitationStyle[] = ["APA", "MLA", "Chicago"];

// What the text box sends. "ask" goes through the router like a typed chat message; the other two
// name their tool, as the buttons do.
type Mode = "ask" | "add_doi" | "rephrase";
type Popover = "summary" | "export" | "compare" | null;

const MODES: Record<Mode, { label: string; placeholder: string; hint: string }> = {
  ask: {
    label: "",
    placeholder: "Ask LitScout, e.g. what about rain? or make it shorter",
    hint: "LitScout picks the tool your message asks for, as in the command-line chat.",
  },
  add_doi: {
    label: "Add paper",
    placeholder: "Paste an arXiv DOI, ID or link",
    hint: "Checks the paper on arXiv and adds it if it fits the question.",
  },
  rephrase: {
    label: "Refine question",
    placeholder: "Add to your question, e.g. what about rain",
    hint: "Adds your words to the question and runs the whole search again (a few minutes).",
  },
};

interface Props {
  session: Session;
  busy: boolean;
  tickedCount: number;
  onChat(body: ChatBody): void;
  onCompare(): void;
}

export function Composer({ session, busy, tickedCount, onChat, onCompare }: Props) {
  const [mode, setMode] = useState<Mode>("ask");
  const [text, setText] = useState("");
  const [popover, setPopover] = useState<Popover>(null);
  const [length, setLength] = useState(session.length);
  const box = useRef<HTMLTextAreaElement>(null);

  // The router can change the length too ("make it shorter"), so the box follows the session.
  useEffect(() => setLength(session.length), [session.length]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && setPopover(null);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const lengthOk = Number.isInteger(length) && length >= 20 && length <= 2000;
  // Summary, citations and export all write about the ranked papers; with none they can only fail.
  const noPapers = session.papers.length === 0;
  const canSend = !busy && text.trim() !== "";

  function send() {
    if (!canSend) return;
    const value = text.trim();
    if (mode === "add_doi") onChat({ message: `add ${value}`, tool: "add_doi" });
    else if (mode === "rephrase") onChat({ message: value, tool: "rephrase" });
    else onChat({ message: value });
    setText("");
    setMode("ask");
  }

  function pickMode(next: Mode) {
    setPopover(null);
    setMode(mode === next ? "ask" : next);
    box.current?.focus();
  }

  function toggle(next: Popover) {
    setPopover(popover === next ? null : next);
  }

  return (
    <div className="composer-dock">
      <div className="composer">
        {popover && (
          <div className="popover" role="dialog" aria-label="Action options">
            {popover === "summary" && (
              <form onSubmit={(event) => {
                event.preventDefault();
                if (busy || !lengthOk) return;
                onChat({ message: `summarize the papers in ${length} words`, tool: "summary", length });
                setPopover(null);
              }}>
                <p className="popover-title">Write a summary</p>
                <p className="muted">Answers the question from the ranked papers only, with citations.</p>
                <div className="row">
                  <label className="length">
                    <input type="number" min={20} max={2000} step={10} value={Number.isNaN(length) ? "" : length}
                           onChange={(event) => setLength(event.target.valueAsNumber)} aria-label="Length in words" />
                    words
                  </label>
                  <button type="submit" className="button-blue" disabled={busy || !lengthOk}>Write summary</button>
                </div>
              </form>
            )}
            {popover === "export" && (
              <div>
                <p className="popover-title">Save the summary</p>
                <p className="muted">
                  Saves the summary with its references as summary.txt in the folder LitScout was started from,
                  on the computer running it. Makes a summary first if there is none.
                </p>
                <button type="button" className="button-blue" disabled={busy}
                        onClick={() => { onChat({ message: "export the summary", tool: "export" }); setPopover(null); }}>
                  Save summary.txt
                </button>
              </div>
            )}
            {popover === "compare" && (
              <div>
                <p className="popover-title">Compare {tickedCount} papers</p>
                <p className="muted">
                  The command line compares papers only when a search starts, so this runs the whole search
                  again with mode compare (a few minutes) and replaces these results.
                </p>
                <button type="button" className="button-blue" disabled={busy || tickedCount < 2}
                        onClick={() => { onCompare(); setPopover(null); }}>
                  Run the search with compare
                </button>
              </div>
            )}
          </div>
        )}

        <div className="actions" role="toolbar" aria-label="Follow-up actions">
          <button type="button" className={`pill ${popover === "summary" ? "pill-on" : ""}`} disabled={busy || noPapers}
                  onClick={() => toggle("summary")}>Summary</button>
          <div className="segmented" role="radiogroup" aria-label="Citation style">
            {STYLES.map((style) => (
              <button key={style} type="button" role="radio" aria-checked={session.style === style}
                      className={session.style === style ? "on" : ""} disabled={busy || noPapers}
                      onClick={() => onChat({ message: `use ${style}`, tool: "citations", style })}>
                {style}
              </button>
            ))}
          </div>
          <button type="button" className={`pill ${mode === "add_doi" ? "pill-on" : ""}`} disabled={busy}
                  onClick={() => pickMode("add_doi")}>Add paper</button>
          <button type="button" className={`pill ${mode === "rephrase" ? "pill-on" : ""}`} disabled={busy}
                  onClick={() => pickMode("rephrase")}>Refine question</button>
          <button type="button" className={`pill ${popover === "export" ? "pill-on" : ""}`} disabled={busy || noPapers}
                  onClick={() => toggle("export")}>Export</button>
          <button type="button" className={`pill ${popover === "compare" ? "pill-on" : ""}`}
                  disabled={busy || tickedCount < 2} onClick={() => toggle("compare")}
                  title={tickedCount < 2 ? "Tick Compare on two or more papers first" : undefined}>
            Compare{tickedCount > 0 ? ` (${tickedCount})` : ""}
          </button>
        </div>

        <form className="prompt prompt-chat" onSubmit={(event) => { event.preventDefault(); send(); }}>
          {mode !== "ask" && (
            <span className="mode-tag">
              {MODES[mode].label}
              <button type="button" onClick={() => setMode("ask")} aria-label={`Stop ${MODES[mode].label}`}><Close /></button>
            </span>
          )}
          <label className="sr-only" htmlFor="chat">Message to LitScout</label>
          <textarea
            id="chat"
            ref={box}
            className={`prompt-input ${mode === "add_doi" ? "mono" : ""}`}
            rows={1}
            value={text}
            disabled={busy}
            placeholder={busy ? "LitScout is working" : MODES[mode].placeholder}
            onChange={(event) => setText(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey) {
                event.preventDefault();
                send();
              }
            }}
          />
          <button type="submit" className="send" disabled={!canSend} aria-label="Send"><ArrowUp /></button>
        </form>
        <p className="composer-hint">{MODES[mode].hint}</p>
      </div>
    </div>
  );
}
