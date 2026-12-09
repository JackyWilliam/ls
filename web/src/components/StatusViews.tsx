import { useEffect, useState } from "react";
import { elapsed } from "../format";

export function InitialView() {
  const steps = [
    ["Ranked papers", "At least five arXiv papers, best match first, each with the reason it fits your question."],
    ["Recommended papers checked", "Each DOI you add is looked up on arXiv; a real paper that fits joins the ranking."],
    ["Keep going", "Refine the question, add a paper, write a cited summary, switch APA / MLA / Chicago, export."],
  ];
  return (
    <section className="initial" aria-label="What you will get">
      {steps.map(([title, text], index) => (
        <div className="initial-step" key={title} style={{ animationDelay: `${120 + index * 90}ms` }}>
          <span className="initial-number mono">0{index + 1}</span>
          <h2>{title}</h2>
          <p>{text}</p>
        </div>
      ))}
    </section>
  );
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

export function SearchingView({ startedAt, question }: { startedAt: number | null; question: string }) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);
  const seconds = startedAt ? Math.max(0, Math.floor((now - startedAt) / 1000)) : null;

  return (
    <section className="searching" aria-live="polite" aria-busy="true">
      <div className="searching-head">
        <div>
          <p className="eyebrow">Searching</p>
          <h2 className="searching-question">{question || "A search is running"}</h2>
        </div>
        <div className="searching-clock mono" aria-label="Time elapsed">
          {seconds === null ? "—:—" : elapsed(seconds)}
        </div>
      </div>
      <div className="scanbar" aria-hidden="true"><span /></div>
      <p className="searching-note">
        {seconds === null
          ? "A search started before this page was opened. Reload the page when it is done."
          : "A search usually takes one to two minutes. LitScout does not report which step it is on; these are the steps it goes through:"}
      </p>
      <ol className="searching-steps">
        {SEARCH_STEPS.map((step) => <li key={step}>{step}</li>)}
      </ol>
    </section>
  );
}

export function EmptyView({ question }: { question: string }) {
  return (
    <section className="empty" aria-live="polite">
      <p className="eyebrow">Research question</p>
      <h2 className="empty-question">{question}</h2>
      <p className="empty-text">No papers were found on arXiv for this question.</p>
      <p className="empty-hint">Try wording the question differently, or name the field it belongs to.</p>
    </section>
  );
}

export function ErrorView({ message, onRetry, canRetry }: { message: string; onRetry(): void; canRetry: boolean }) {
  return (
    <section className="error" role="alert">
      <p className="eyebrow">The search did not finish</p>
      <p className="error-message">{message}</p>
      {canRetry && <button type="button" className="primary" onClick={onRetry}>Try again</button>}
    </section>
  );
}
