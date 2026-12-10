import { replyBlocks } from "../format";
import { CopyButton } from "./CopyButton";

/** A chat reply laid out as paragraphs, bullet lists and a reference list. The words are the tool's own. */
export function ReplyText({ text }: { text: string }) {
  return (
    <div className="reply-text">
      {replyBlocks(text).map((block, index) => {
        if (block.kind === "list") {
          return <ul key={index}>{block.items.map((item, i) => <li key={i}>{item}</li>)}</ul>;
        }
        if (block.kind === "section") {
          return (
            <div key={index} className="section">
              <p className="section-heading">{block.heading}</p>
              <ul>{block.items.map((item, i) => <li key={i}>{item}</li>)}</ul>
            </div>
          );
        }
        if (block.kind === "references") {
          return (
            <div key={index} className="refs">
              <p className="refs-heading">{block.heading}</p>
              {block.items.map((item, i) => (
                <p key={i} className="ref">
                  <span>{item}</span>
                  <CopyButton text={item} label="Copy citation" compact />
                </p>
              ))}
            </div>
          );
        }
        return <p key={index}>{block.text}</p>;
      })}
    </div>
  );
}
