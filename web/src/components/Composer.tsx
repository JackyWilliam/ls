import { useCallback, useEffect, useRef, useState } from "react";
import type { ChatBody, CitationStyle, Session } from "../api/types";
import { useDismiss } from "../hooks/useDismiss";
import { ArrowUp, Close } from "./Icons";

const STYLES: CitationStyle[] = ["APA", "MLA", "Chicago"];

// What the text box sends. "ask" goes through the router like a typed chat message; the other two
// name their tool, as the buttons do.
type Mode = "ask" | "add_doi" | "rephrase";
type Popover = "summary" | "compare" | null;

const MODES: Record<Mode, { label: string; placeholder: string; hint: string }> = {
  ask: {
    label: "",
    placeholder: "Ask LitScout, e.g. what about rain? or make it shorter",
    hint: "LitScout picks the tool your message asks for, as in the command-line chat.",
  },
  add_doi: {
    label: "Add paper",
    placeholder: "Paste an arXiv DOI, ID or link",
    hint: "Checks the paper on arXiv and adds it if it fits the question. Then the box goes back to normal questions.",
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
  const [style, setStyle] = useState<CitationStyle>(session.style);
  const box = useRef<HTMLTextAreaElement>(null);
  const popoverRef = useRef<HTMLDivElement>(null);
  const actionsRef = useRef<HTMLDivElement>(null);
  const close = useCallback(() => setPopover(null), []);
  // A click on the action buttons is left to their own toggle; anywhere else closes the popover.
  useDismiss(popover !== null, [popoverRef, actionsRef], close);

  // The router can change the length and style too ("make it shorter", "use MLA"), so the form follows.
  useEffect(() => setLength(session.length), [session.length]);
  useEffect(() => setStyle(session.style), [session.style]);

  const lengthOk = Number.isInteger(length) && length >= 20 && length <= 2000;
  // A summary is written from the ranked papers; with none it can only fail.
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

  return (
    <div className="composer-dock">
      <div className="composer">
        {popover && (
          <div className="popover" role="dialog" aria-label="Action options" ref={popoverRef}>
            {popover === "summary" && (
              <form onSubmit={(event) => {
                event.preventDefault();
                if (busy || !lengthOk) return;
                onChat({ message: `summarize the papers in ${length} words in ${style}`, tool: "summary", length, style });
                setPopover(null);
              }}>
                <p className="popover-title">Write a summary</p>
                <p className="muted">Answers the question from the ranked papers only, with citations.</p>
                <div className="fields">
                  <label className="field">
                    <span>Length</span>
                    <span className="field-row">
                      <input type="number" min={20} max={2000} step={10} value={Number.isNaN(length) ? "" : length}
                             onChange={(event) => setLength(event.target.valueAsNumber)} />
                      words
                    </span>
                  </label>
                  <label className="field">
                    <span>Citation style</span>
                    <select value={style} onChange={(event) => setStyle(event.target.value as CitationStyle)}>
                      {STYLES.map((option) => <option key={option} value={option}>{option}</option>)}
                    </select>
                  </label>
                </div>
                {!lengthOk && <p className="field-error">Choose between 20 and 2000 words.</p>}
                <div className="popover-actions">
                  <button type="button" className="button-grey" onClick={close}>Cancel</button>
                  <button type="submit" className="button-blue" disabled={busy || !lengthOk}>Write summary</button>
                </div>
              </form>
            )}
            {popover === "compare" && (
              <div>
                <p className="popover-title">Compare {tickedCount} papers</p>
                <p className="muted">
                  The command line compares papers only when a search starts, so this runs the whole search
                  again with mode compare (a few minutes) and replaces these results.
                </p>
                <div className="popover-actions">
                  <button type="button" className="button-grey" onClick={close}>Cancel</button>
                  <button type="button" className="button-blue" disabled={busy || tickedCount < 2}
                          onClick={() => { onCompare(); setPopover(null); }}>
                    Run the search with compare
                  </button>
                </div>
              </div>
            )}
          </div>
        )}

        <div className="actions" role="toolbar" aria-label="Follow-up actions" ref={actionsRef}>
          <button type="button" className={`pill ${popover === "summary" ? "pill-on" : ""}`} disabled={busy || noPapers}
                  onClick={() => setPopover(popover === "summary" ? null : "summary")}>Summary</button>
          <button type="button" className={`pill ${mode === "add_doi" ? "pill-on" : ""}`} disabled={busy}
                  onClick={() => pickMode("add_doi")}>Add paper</button>
          <button type="button" className={`pill ${mode === "rephrase" ? "pill-on" : ""}`} disabled={busy}
                  onClick={() => pickMode("rephrase")}>Refine question</button>
          <button type="button" className={`pill ${popover === "compare" ? "pill-on" : ""}`}
                  disabled={busy || tickedCount < 2} onClick={() => setPopover(popover === "compare" ? null : "compare")}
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
