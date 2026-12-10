import { useCallback, useRef, useState } from "react";
import type { ChatBody, CitationStyle } from "../api/types";
import { useDismiss } from "../hooks/useDismiss";
import { CopyButton } from "./CopyButton";
import { Check } from "./Icons";
import { ReplyText } from "./ReplyText";

const STYLES: CitationStyle[] = ["APA", "MLA", "Chicago"];
// The same rule web_server.py applies: a plain file name, no folder.
const FILE_NAME = /^[A-Za-z0-9_][A-Za-z0-9_. -]{0,99}$/;

interface Props {
  text: string;
  style: CitationStyle;
  latest: boolean;
  busy: boolean;
  onChat(body: ChatBody): void;
}

/**
 * The summary as one card. The chat tools keep one current summary: the citations tool rewrites its
 * citations and export saves it, so those two act on this card instead of adding new messages.
 */
export function SummaryCard({ text, style, latest, busy, onChat }: Props) {
  const [menu, setMenu] = useState<"style" | "export" | null>(null);
  const [fileName, setFileName] = useState("summary.txt");
  const styleRef = useRef<HTMLDivElement>(null);
  const exportRef = useRef<HTMLDivElement>(null);
  const close = useCallback(() => setMenu(null), []);
  useDismiss(menu === "style", [styleRef], close);
  useDismiss(menu === "export", [exportRef], close);

  const nameOk = FILE_NAME.test(fileName.trim());

  return (
    <div className={`summary-card ${latest ? "" : "summary-old"}`}>
      <div className="summary-head">
        <span className="summary-label">Summary</span>
        {latest ? (
          <div className="menu-wrap" ref={styleRef}>
            <button type="button" className="menu-button" disabled={busy} aria-haspopup="menu"
                    aria-expanded={menu === "style"} onClick={() => setMenu(menu === "style" ? null : "style")}>
              {style} citations <span aria-hidden="true">▾</span>
            </button>
            {menu === "style" && (
              <div className="menu" role="menu">
                {STYLES.map((option) => (
                  <button key={option} type="button" role="menuitemradio" aria-checked={option === style}
                          onClick={() => {
                            setMenu(null);
                            if (option !== style) onChat({ message: `use ${option}`, tool: "citations", style: option });
                          }}>
                    <span className="menu-check">{option === style && <Check />}</span>{option}
                  </button>
                ))}
              </div>
            )}
          </div>
        ) : (
          <span className="summary-note">Earlier version</span>
        )}
      </div>

      <ReplyText text={text} />

      {latest && (
        <div className="summary-foot">
          <CopyButton text={text} label="Copy summary" />
          <div className="menu-wrap" ref={exportRef}>
            <button type="button" className="pill pill-small" disabled={busy} aria-expanded={menu === "export"}
                    onClick={() => setMenu(menu === "export" ? null : "export")}>Export .txt</button>
            {menu === "export" && (
              <form className="popover popover-up" onSubmit={(event) => {
                event.preventDefault();
                if (busy || !nameOk) return;
                const name = fileName.trim();
                onChat({ message: `export the summary as ${name}`, tool: "export", file_name: name });
                setMenu(null);
              }}>
                <p className="popover-title">Export the summary</p>
                <p className="muted">
                  Saves this summary and its references as a text file in the exports folder of the LitScout project, on this computer. A file with the same name is replaced.
                </p>
                <label className="field">
                  <span>File name</span>
                  <input value={fileName} onChange={(event) => setFileName(event.target.value)} autoFocus />
                </label>
                {!nameOk && <p className="field-error">Use a plain file name such as snow_summary.txt.</p>}
                <div className="popover-actions">
                  <button type="button" className="button-grey" onClick={close}>Cancel</button>
                  <button type="submit" className="button-blue" disabled={busy || !nameOk}>Save</button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
