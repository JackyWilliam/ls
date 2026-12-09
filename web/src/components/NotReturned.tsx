// A visible gap: something the command line prints but the research code does not return to the page.
// It is shown on purpose instead of being filled in by the web layer (see web/DESIGN.md, "Known gaps").

export function NotReturned({ what, note }: { what: string; note: string }) {
  return (
    <div className="gap" role="note">
      <div className="gap-head">
        <span className="gap-what">{what}</span>
        <span className="gap-tag">Not returned by the backend</span>
      </div>
      <p className="gap-note">{note}</p>
    </div>
  );
}
