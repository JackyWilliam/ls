import { useState } from "react";
import { Check, Copy } from "./Icons";

/** Copies text to the clipboard. A browser that refuses (no permission, not a secure page) shows "Copy failed". */
export function CopyButton({ text, label = "Copy", compact = false }: { text: string; label?: string; compact?: boolean }) {
  const [state, setState] = useState<"idle" | "done" | "failed">("idle");

  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setState("done");
    } catch {
      setState("failed");
    }
    window.setTimeout(() => setState("idle"), 1600);
  }

  const shown = state === "done" ? "Copied" : state === "failed" ? "Copy failed" : label;
  return (
    <button type="button" className={compact ? "copy-icon" : "pill pill-small"} onClick={() => void copy()}
            aria-label={compact ? `${label}: ${shown}` : undefined} title={compact ? shown : undefined}>
      {state === "done" ? <Check /> : <Copy />}
      {!compact && <span>{shown}</span>}
    </button>
  );
}
