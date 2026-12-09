import { useEffect, useMemo, useState } from "react";
import { ApiError, httpApi } from "./api/client";
import { demoSetup, demoStateFromUrl } from "./api/demo";
import type { ChatBody, Phase, ResearchBody, Session } from "./api/types";
import { AskPanel, parsePaperList } from "./components/AskPanel";
import { ContinuePanel, type ChatFailure, type Pending } from "./components/ContinuePanel";
import { DemoBanner, DemoBar } from "./components/DemoBar";
import { PaperDetail } from "./components/PaperDetail";
import { Recommended, ResultsHeader, ResultsList } from "./components/ResultsList";
import { EmptyView, ErrorView, InitialView, SearchingView } from "./components/StatusViews";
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
  const [lastRequest, setLastRequest] = useState<ResearchBody | null>(
    demo && demo.boot.question ? { question: demo.boot.question, papers: parsePaperList(demo.boot.papersText) } : null,
  );
  const [startedAt, setStartedAt] = useState<number | null>(demoState === "searching" ? Date.now() - 37_000 : null);
  const [selected, setSelected] = useState<number | null>(demo?.boot.session?.papers[0]?.position ?? null);
  const [ticked, setTicked] = useState<string[]>([]);
  const [pending, setPending] = useState<Pending | null>(null);
  const [failure, setFailure] = useState<ChatFailure | null>(null);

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
        setSelected(response.session?.papers[0]?.position ?? null);
        if (response.session) setQuestion(response.session.spoken);
      },
      (reason) => {
        setError(messageOf(reason));
        setPhase("error");
      },
    );
  }, []);

  const busy = phase === "searching" || pending !== null;

  async function runSearch(body: ResearchBody) {
    setPhase("searching");
    setStartedAt(Date.now());
    setError(null);
    setSession(null);
    setSelected(null);
    setTicked([]);
    setFailure(null);
    setLastRequest(body);
    try {
      const response = await api.research(body);
      setSession(response.session);
      setPhase(phaseFor(response.session));
      setSelected(response.session?.papers[0]?.position ?? null);
    } catch (reason) {
      setError(messageOf(reason));
      setPhase("error");
    }
  }

  async function runChat(body: ChatBody) {
    setPending({ message: body.message, tool: body.tool });
    setFailure(null);
    try {
      const response = await api.chat(body);
      setSession(response.session);
      if (response.tool === "rephrase") {
        // A new search ran: the old positions and ticks no longer point at the same papers.
        setSelected(response.session.papers[0]?.position ?? null);
        setTicked([]);
        setQuestion(response.session.spoken);
      }
      if (response.session.papers.length === 0) setPhase("empty");
    } catch (reason) {
      setFailure({ message: body.message, error: messageOf(reason) });
    } finally {
      setPending(null);
    }
  }

  const selectedPaper = useMemo(
    () => session?.papers.find((paper) => paper.position === selected) ?? null,
    [session, selected],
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

  const compact = phase !== "initial";

  return (
    <div className={`app phase-${phase}`}>
      {demo && <DemoBanner />}
      <header className="topbar">
        <a className="wordmark" href={demo ? "?demo=initial" : "./"}>Lit<em>Scout</em></a>
        <span className="topbar-note mono">arXiv · llama3.2 on this computer</span>
        <span className={`status-dot ${busy ? "busy" : ""}`} aria-live="polite">
          {busy ? "Working" : "Ready"}
        </span>
      </header>

      <main className="page">
        <AskPanel
          question={question}
          papersText={papersText}
          onQuestion={setQuestion}
          onPapersText={setPapersText}
          busy={busy}
          compact={compact}
          onSubmit={() => void runSearch({ question: question.trim(), papers: parsePaperList(papersText) })}
        />

        {phase === "initial" && <InitialView />}
        {phase === "searching" && <SearchingView startedAt={startedAt} question={lastRequest?.question ?? question} />}
        {phase === "error" && (
          <ErrorView message={error ?? "Something went wrong."} canRetry={lastRequest !== null}
                     onRetry={() => lastRequest && void runSearch(lastRequest)} />
        )}
        {phase === "empty" && session && <EmptyView question={session.question} />}

        {phase === "results" && session && (
          <>
            <ResultsHeader session={session} />
            <div className="workspace">
              <div className="list-column">
                <Recommended entries={session.entries} />
                <h2 className="section-title">Ranked papers <span className="mono muted">best match first</span></h2>
                <ResultsList
                  papers={session.papers}
                  selected={selected}
                  onSelect={setSelected}
                  ticked={ticked.filter((key) => session.papers.some((paper) => paperKey(paper) === key))}
                  onTick={toggleTick}
                  disabled={busy}
                />
              </div>
              <PaperDetail key={selectedPaper?.position ?? 0} paper={selectedPaper} />
            </div>
            <ContinuePanel
              session={session}
              pending={pending}
              failure={failure}
              busy={busy}
              ticked={ticked}
              onChat={(body) => void runChat(body)}
              onCompare={compare}
            />
          </>
        )}
      </main>
      {demoState && <DemoBar state={demoState} />}
    </div>
  );
}
