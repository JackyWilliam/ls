import { DEMO_STATES, type DemoState } from "../api/demo";

export function DemoBanner() {
  return (
    <div className="demo-banner" role="note">
      Sample data — made-up papers to preview the page. Nothing here comes from arXiv or Ollama.
    </div>
  );
}

export function DemoBar({ state }: { state: DemoState }) {
  return (
    <nav className="demo-bar" aria-label="Preview states">
      <span className="demo-bar-label mono">Demo</span>
      {DEMO_STATES.map((name) => (
        <a key={name} href={`?demo=${name}`} className={name === state ? "on" : ""} aria-current={name === state}>
          {name}
        </a>
      ))}
    </nav>
  );
}
