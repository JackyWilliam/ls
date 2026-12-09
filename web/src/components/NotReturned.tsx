// A visible gap: something the command line prints but the research code does not return to the page.
// It is shown on purpose instead of being filled in by the web layer (see web/DESIGN.md, "Known gaps").

export function NotReturned({ what, note }: { what: string; note: string }) {
  return (
    <div className="slip" role="note">
      <div className="slip-head">
        <span className="slip-what">{what}</span>
        <span className="slip-stamp">Not returned by the backend</span>
      </div>
      <p className="slip-note">{note}</p>
    </div>
  );
}
