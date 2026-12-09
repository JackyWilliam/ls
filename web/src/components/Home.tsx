import { useEffect, useRef, useState } from "react";
import { EXAMPLES } from "../examples";
import { ArrowUp, Plus } from "./Icons";

/** Recommended papers as the researcher typed them: one per line, or separated by commas or spaces. */
export function parsePaperList(text: string): string[] {
  const items = text.split(/[\s,]+/).map((item) => item.trim()).filter(Boolean);
  return items.filter((item, index) => items.indexOf(item) === index);
}

interface Props {
  question: string;
  papersText: string;
  onQuestion(value: string): void;
  onPapersText(value: string): void;
  onSubmit(): void;
  busy: boolean;
}

export function Home({ question, papersText, onQuestion, onPapersText, onSubmit, busy }: Props) {
  const [showPapers, setShowPapers] = useState(papersText.trim() !== "");
  const box = useRef<HTMLTextAreaElement>(null);
  const paperCount = parsePaperList(papersText).length;
  const canSend = !busy && question.trim() !== "";

  useEffect(() => box.current?.focus(), []);

  return (
    <section className="home" aria-label="Ask a research question">
      <h1 className="home-title">What do you want to read about?</h1>
      <p className="home-sub">
        Ask the way you would say it. LitScout searches arXiv, reads each abstract, ranks what fits
        your question, and checks any papers someone recommended to you.
      </p>

      <form
        className="prompt"
        onSubmit={(event) => {
          event.preventDefault();
          if (canSend) onSubmit();
        }}
      >
        <label className="sr-only" htmlFor="question">Research question</label>
        <textarea
          id="question"
          ref={box}
          className="prompt-input"
          rows={2}
          value={question}
          placeholder="Ask a research question"
          onChange={(event) => onQuestion(event.target.value)}
          onKeyDown={(event) => {
            // Enter sends, as in a chat box; Shift+Enter keeps a new line.
            if (event.key === "Enter" && !event.shiftKey) {
              event.preventDefault();
              if (canSend) onSubmit();
            }
          }}
        />
        {showPapers && (
          <div className="prompt-papers">
            <label htmlFor="papers">Papers someone recommended to you</label>
            <textarea
              id="papers"
              className="mono"
              rows={2}
              value={papersText}
              placeholder="arXiv DOI, ID or link, one per line"
              onChange={(event) => onPapersText(event.target.value)}
            />
          </div>
        )}
        <div className="prompt-bar">
          <button type="button" className={`pill ${showPapers ? "pill-on" : ""}`}
                  onClick={() => setShowPapers(!showPapers)} aria-expanded={showPapers}>
            <Plus /> Recommended papers{paperCount > 0 ? ` (${paperCount})` : ""}
          </button>
          <button type="submit" className="send" disabled={!canSend} aria-label="Search arXiv">
            <ArrowUp />
          </button>
        </div>
      </form>

      <div className="suggestions" aria-label="Example questions">
        {EXAMPLES.map((example) => (
          <button
            key={example.label}
            type="button"
            className="suggestion"
            onClick={() => {
              onQuestion(example.question);
              onPapersText(example.papers.join("\n"));
              setShowPapers(example.papers.length > 0);
              box.current?.focus();
            }}
          >
            <span className="suggestion-kind">{example.label}</span>
            <span className="suggestion-text">{example.question}</span>
          </button>
        ))}
      </div>
    </section>
  );
}
