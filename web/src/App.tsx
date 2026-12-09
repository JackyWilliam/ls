import { useEffect, useMemo, useRef, useState } from "react";
import { ApiError, httpApi } from "./api/client";
import { demoSetup, demoStateFromUrl } from "./api/demo";
import type { ChatBody, Paper, Phase, ResearchBody, Session } from "./api/types";
import { Composer } from "./components/Composer";
import { Conversation, type ChatFailure, type Pending } from "./components/Conversation";
import { DemoBar } from "./components/DemoBar";
import { Home, parsePaperList } from "./components/Home";
import { Compose } from "./components/Icons";
import { PaperPanel } from "./components/PaperPanel";
import { paperKey } from "./format";

const demoState = demoStateFromUrl();
const demo = demoState ? demoSetup(demoState) : null;
const api = demo ? demo.api : httpApi;

function phaseFor(session: Session | null): Phase {
  if (!session) return "initial";
  return session.papers.length > 0 ? "results" : "empty";
}

function messageOf(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return error instanceof Error ? error.message : String(error);
}

export default function App() {
  const [phase, setPhase] = useState<Phase>(demo?.boot.phase ?? "initial");
  const [session, setSession] = useState<Session | null>(demo?.boot.session ?? null);
  const [error, setError] = useState<string | null>(demo?.boot.error ?? null);
  const [question, setQuestion] = useState(demo?.boot.question ?? "");
  const [papersText, setPapersText] = useState(demo?.boot.papersText ?? "");
  const [request, setRequest] = useState<ResearchBody | null>(
    demo && demo.boot.question ? { question: demo.boot.question, papers: parsePaperList(demo.boot.papersText) } : null,
  );
  const [startedAt, setStartedAt] = useState<number | null>(demoState === "searching" ? Date.now() - 37_000 : null);
  const [openPaper, setOpenPaper] = useState<number | null>(null);
  const [ticked, setTicked] = useState<string[]>([]);
  const [pending, setPending] = useState<Pending | null>(null);
  const [failure, setFailure] = useState<ChatFailure | null>(null);
  const bottom = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (demo) return;
    // After a reload the server still holds the current research (or is still working on one).
    api.getSession().then(
      (response) => {
        if (response.busy && !response.session) {
          setPhase("searching");
          return;
        }
        setSession(response.session);
        setPhase(phaseFor(response.session));
        if (response.session) setQuestion(response.session.spoken);
      },
      (reason) => {
        setError(messageOf(reason));
        setPhase("error");
      },
    );
  }, []);

  // New turns appear at the bottom, as in a chat.
  const turns = session?.thread.length ?? 0;
  useEffect(() => {
    if (pending || failure || turns > 0) bottom.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [turns, pending, failure]);

  const busy = phase === "searching" || pending !== null;

  async function runSearch(body: ResearchBody) {
    setPhase("searching");
    setStartedAt(Date.now());
    setError(null);
    setSession(null);
    setOpenPaper(null);
    setTicked([]);
    setFailure(null);
    setRequest(body);
    window.scrollTo({ top: 0 });
    try {
      const response = await api.research(body);
      setSession(response.session);
      setPhase(phaseFor(response.session));
    } catch (reason) {
      setError(messageOf(reason));
      setPhase("error");
    }
  }

  async function runChat(body: ChatBody) {
    setPending({ message: body.message, tool: body.tool });
    setFailure(null);
    const before = session?.question;
    try {
      const response = await api.chat(body);
      setSession(response.session);
      // rephrase answers with an error text and leaves the session as it was when its search fails,
      // so only a changed question means the list was replaced.
      if (response.tool === "rephrase" && response.session.question !== before) {
        setOpenPaper(null);
        setTicked([]);
        setQuestion(response.session.spoken);
      }
      setPhase(phaseFor(response.session));
    } catch (reason) {
      setFailure({ message: body.message, error: messageOf(reason) });
    } finally {
      setPending(null);
    }
  }

  const paper = useMemo(
    () => session?.papers.find((item) => item.position === openPaper) ?? null,
    [session, openPaper],
  );

  function toggleTick(key: string) {
    setTicked((current) => (current.includes(key) ? current.filter((item) => item !== key) : [...current, key]));
  }

  function compare() {
    if (!session) return;
    // The CLI only compares at the start of a request, so this is a new request with the same inputs
    // the rephrase tool would use: the spoken question and the papers given so far.
    void runSearch({ question: session.spoken, papers: session.entries, mode: "compare", selected_papers: ticked });
  }

  function newResearch() {
    setPhase("initial");
    setQuestion("");
    setPapersText("");
    setOpenPaper(null);
    setFailure(null);
  }

  const home = phase === "initial";
  const liveTicks = session ? ticked.filter((key) => session.papers.some((item) => paperKey(item) === key)) : [];

  return (
    <div className={`app ${home ? "is-home" : "is-chat"} ${paper ? "has-panel" : ""}`}>
      <header className="topbar">
        <a className="brand" href={demo ? "?demo=initial" : "./"}>
          <span className="brand-mark" aria-hidden="true">L</span>LitScout
        </a>
        <span className={`status ${busy ? "status-busy" : ""}`} aria-live="polite">
          <span className="status-text">{busy ? "Working" : "Ready"}</span>
        </span>
        {!home && (
          <button type="button" className="pill" onClick={newResearch} disabled={busy}>
            <Compose /> New research
          </button>
        )}
      </header>
      {demoState && <DemoBar state={demoState} />}

      <main className="main">
        {home ? (
          <Home
            question={question}
            papersText={papersText}
            onQuestion={setQuestion}
            onPapersText={setPapersText}
            busy={busy}
            onSubmit={() => void runSearch({ question: question.trim(), papers: parsePaperList(papersText) })}
          />
        ) : (
          <Conversation
            phase={phase}
            request={request}
            session={session}
            error={error}
            startedAt={startedAt}
            pending={pending}
            failure={failure}
            openPaper={openPaper}
            ticked={liveTicks}
            busy={busy}
            onOpen={(item: Paper) => setOpenPaper(item.position === openPaper ? null : item.position)}
            onTick={toggleTick}
            onRetry={() => request && void runSearch(request)}
            onEdit={() => {
              if (request) {
                setQuestion(request.question);
                setPapersText(request.papers.join("\n"));
              }
              setPhase("initial");
            }}
          />
        )}
        <div ref={bottom} />
      </main>

      {!home && session && phase === "results" && (
        <Composer session={session} busy={busy} tickedCount={liveTicks.length}
                  onChat={(body) => void runChat(body)} onCompare={compare} />
      )}
      {paper && <PaperPanel key={paper.position} paper={paper} onClose={() => setOpenPaper(null)} />}
    </div>
  );
}
