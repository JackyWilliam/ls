import { DEMO_STATES, type DemoState } from "../api/demo";

export function DemoBar({ state }: { state: DemoState }) {
  return (
    <div className="demo" role="note">
      <span>Sample data: made-up papers to preview the page. Nothing here comes from arXiv or Ollama.</span>
      <nav className="segmented segmented-small" aria-label="Preview states">
        {DEMO_STATES.map((name) => (
          <a key={name} href={`?demo=${name}`} className={name === state ? "on" : ""} aria-current={name === state}>
            {name}
          </a>
        ))}
      </nav>
    </div>
  );
}
