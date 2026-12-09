import { useState } from "react";
import { EXAMPLES } from "../examples";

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
  compact: boolean;
}

export function AskPanel({ question, papersText, onQuestion, onPapersText, onSubmit, busy, compact }: Props) {
  const [showPapers, setShowPapers] = useState(papersText.trim() !== "");
  const paperCount = parsePaperList(papersText).length;
  const papersOpen = showPapers || paperCount > 0;

  return (
    <section className={`ask ${compact ? "ask-compact" : ""}`} aria-label="Ask a research question">
      {!compact && (
        <div className="ask-intro">
          <p className="eyebrow">Literature review on arXiv</p>
          <h1 className="ask-title">What do you want to read about?</h1>
          <p className="ask-lede">
            Ask the way you would say it out loud. LitScout searches arXiv, screens each abstract against your
            question, ranks what fits, and checks any papers someone recommended to you.
          </p>
        </div>
      )}
      <form
        className="ask-form"
        onSubmit={(event) => {
          event.preventDefault();
          if (!busy && question.trim()) onSubmit();
        }}
      >
        <label className="field-label" htmlFor="question">Research question</label>
        <textarea
          id="question"
          className="ask-question"
          rows={compact ? 2 : 3}
          value={question}
          disabled={busy}
          placeholder="umm so like, how do self-driving cars, you know, see the road when it snows?"
          onChange={(event) => onQuestion(event.target.value)}
          onKeyDown={(event) => {
            // Enter sends, as in a chat box; Shift+Enter keeps a new line.
            if (event.key === "Enter" && !event.shiftKey) {
              event.preventDefault();
              if (!busy && question.trim()) onSubmit();
            }
          }}
        />
        {papersOpen ? (
          <div className="ask-papers">
            <label className="field-label" htmlFor="papers">
              Recommended papers <span className="field-hint">optional · arXiv DOI, ID or link, one per line</span>
            </label>
            <textarea
              id="papers"
              className="ask-paper-list mono"
              rows={2}
              value={papersText}
              disabled={busy}
              placeholder="10.48550/arXiv.1706.03762"
              onChange={(event) => onPapersText(event.target.value)}
            />
          </div>
        ) : (
          <button type="button" className="link-button" disabled={busy} onClick={() => setShowPapers(true)}>
            + Add papers someone recommended to you
          </button>
        )}
        <div className="ask-actions">
          <button type="submit" className="primary" disabled={busy || !question.trim()}>
            {busy ? "Working…" : compact ? "New search" : "Search arXiv"}
          </button>
          {paperCount > 0 && <span className="ask-count mono">{paperCount} recommended to check</span>}
        </div>
      </form>
      {!compact && (
        <div className="examples" aria-label="Example questions">
          <span className="examples-label">Try a test question</span>
          {EXAMPLES.map((example) => (
            <button
              key={example.label}
              type="button"
              className="example"
              disabled={busy}
              onClick={() => {
                onQuestion(example.question);
                onPapersText(example.papers.join("\n"));
                setShowPapers(example.papers.length > 0);
              }}
            >
              <span className="example-kind">{example.label}</span>
              <span className="example-text">{example.question}</span>
            </button>
          ))}
        </div>
      )}
    </section>
  );
}
