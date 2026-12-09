// Demo mode (?demo=initial|searching|results|empty|error): sample data that shows every state of the
// page without Ollama or arXiv. Every title, author and arXiv ID below is made up, and the page shows a
// "Sample data" banner whenever this file is in use. Real use never loads it.

import type { Api } from "./client";
import { ApiError } from "./client";
import type { ChatBody, Paper, Phase, ResearchBody, Session } from "./types";

export type DemoState = Phase;
export const DEMO_STATES: DemoState[] = ["initial", "searching", "results", "empty", "error"];

export interface Boot {
  phase: Phase;
  session: Session | null;
  error: string | null;
  question: string;
  papersText: string;
}

export function demoStateFromUrl(): DemoState | null {
  const value = new URLSearchParams(window.location.search).get("demo");
  return DEMO_STATES.find((state) => state === value) ?? null;
}

const SPOKEN = "umm so like, how do self-driving cars, you know, see the road when it snows?";
const QUESTION = "How do self-driving cars see the road when it snows?";
const ERROR_TEXT =
  "Sorry, arXiv or Ollama could not be reached. arXiv is not answering searches right now. " +
  "It may be limiting requests: wait a few minutes and try again.";

function numbered(sentences: string[]): string {
  return sentences.map((sentence, index) => `[S${index + 1}] ${sentence}`).join("\n");
}

function paper(position: number, id: string, title: string, authors: string[], year: string,
               sentences: string[], extra: Partial<Paper>): Paper {
  return {
    position, title, authors, year,
    arxiv_id: `${id}v1`,
    doi: `10.48550/arXiv.${id}`,
    link: `http://arxiv.org/abs/${id}v1`,
    abstract: sentences.join(" "),
    numbered_abstract: numbered(sentences),
    fits: true,
    strict: true,
    reason: "It covers every part of your question: self-driving cars, road, snow.",
    description: {
      explanation: "Sample explanation in plain words, written from this paper's abstract only.",
      quote: sentences[0],
      key_points: sentences.slice(0, 3).map((sentence, index) => `- ${sentence} [S${index + 1}]`).join("\n"),
      details: {
        task: { value: "Sample task", quote: sentences[0] },
        method: { value: "Sample method", quote: sentences[1] ?? sentences[0] },
        results: { value: "Sample result", quote: sentences[sentences.length - 1] },
      },
    },
    ...extra,
  };
}

const MANY_AUTHORS = Array.from({ length: 120 }, (_, index) => `Sample Author${index + 1}`);

const PAPERS: Paper[] = [
  paper(1, "0000.00001", "Sample: Finding lane markings on snow-covered roads with camera and LiDAR fusion",
    ["Ada Sample", "Ben Example", "Chen Placeholder"], "2022", [
      "Snow hides lane markings, which most camera-based lane detectors depend on.",
      "We fuse camera images with LiDAR intensity to recover the lane boundaries under snow.",
      "On a winter driving dataset our method finds 18% more lane boundaries than a camera-only baseline.",
      "It runs in real time on an in-vehicle computer.",
    ], {}),
  paper(2, "0000.00002", "Sample: Removing falling snow from LiDAR point clouds",
    ["Dana Fictional", "Eli Mock"], "2021", [
      "Falling snow scatters LiDAR beams and fills point clouds with false returns.",
      "We present a filter that removes snow points using their intensity and distance.",
      "The filter keeps 97% of real road points while removing most of the snow.",
    ], { recommended: true }),
  paper(3, "0000.00003",
    "Sample: A very long survey title about perception for automated vehicles in adverse weather, " +
    "covering rain, fog, snow, glare and the sensors, datasets and benchmarks used to study them",
    MANY_AUTHORS, "2023", [
      "Bad weather is one of the main open problems for the perception of automated vehicles.",
      "This survey reviews camera, LiDAR and radar methods for rain, fog and snow.",
      "We list the public datasets recorded in adverse weather and compare the reported results.",
    ], { strict: false, reason: "It covers self-driving cars, snow, but says nothing about road." }),
  paper(4, "0000.00004", "Sample: Radar keeps working when cameras are blinded by snow", [], "", [
    "Cameras and LiDAR degrade in heavy snow, while radar is barely affected.",
    "We train a detector on radar alone and test it in snowstorms.",
  ], {}),
  paper(5, "0000.00005", "Sample: Simulating snowfall to train road segmentation networks",
    ["Fay Template"], "2020", [
      "Real snowy driving data is scarce and hard to label.",
      "We add simulated snowfall to clear-weather images to train road segmentation.",
      "Networks trained this way segment the drivable road better on real snowy images.",
    ], {}),
  paper(6, "0000.00006", "Sample: Winter road friction estimation from vehicle sensors",
    ["Gus Dummy", "Hana Proxy"], "2019", [
      "Snow and ice change how much grip the tyres have on the road.",
      "We estimate road friction from wheel speed and steering signals.",
    ], { fits: false, weaker: true, strict: false,
         reason: "Its title and abstract say nothing about self-driving cars." }),
];

const SUMMARY_APA =
  "Snow hides lane markings, so camera and LiDAR fusion helps find lane boundaries (Sample et al., 2022). " +
  "Falling snow fills LiDAR point clouds with false returns that can be filtered out (Fictional & Mock, 2021). " +
  "Radar keeps working when cameras are blinded by snow (Unknown, n.d.).\n\n" +
  "References (APA)\n" +
  "Fictional, D., & Mock, E. (2021). Sample: Removing falling snow from LiDAR point clouds. arXiv. https://doi.org/10.48550/arXiv.0000.00002\n" +
  "Sample, A., Example, B., & Placeholder, C. (2022). Sample: Finding lane markings on snow-covered roads with camera and LiDAR fusion. arXiv. https://doi.org/10.48550/arXiv.0000.00001\n" +
  "Unknown. (n.d.). Sample: Radar keeps working when cameras are blinded by snow. arXiv. https://doi.org/10.48550/arXiv.0000.00004";

// The explainer failing on one paper, as the command line allows: that part is simply not printed.
PAPERS[3].description = { ...PAPERS[3].description!, explanation: null, quote: null };

const REPORTS: Session["reports"] = [
  { given: "10.48550/arXiv.0000.00002", status: "fits", note: "", title: PAPERS[1].title, link: PAPERS[1].link,
    position: 2, reason: null },
  { given: "10.48550/arXiv.1706.03762", status: "unfit", note: "", title: "Sample: A paper about something else",
    link: "http://arxiv.org/abs/0000.00009v1", position: null,
    reason: "Its title and abstract say nothing about self-driving cars, road, snow." },
  { given: "10.48550/arXiv.2101.99999", status: "broken", note: "arXiv has no paper with the ID 2101.99999. The DOI is broken: no paper exists.",
    title: null, link: null, position: null, reason: null },
];

const ANALYSIS = {
  mode: "compare",
  heading: "CROSS-PAPER ANALYSIS",
  text: "Shared findings:\n- Snow hides what cameras rely on, so both papers add LiDAR. [P1:S1; P2:S1]\n\n" +
    "Key differences:\n- One finds lanes, the other removes snow points. [P1:S2; P2:S2]",
  error: null,
};

function sampleSession(): Session {
  return {
    spoken: SPOKEN,
    question: QUESTION,
    entries: ["10.48550/arXiv.0000.00002", "10.48550/arXiv.1706.03762", "10.48550/arXiv.2101.99999"],
    reports: REPORTS,
    arxiv_complete: true,
    analysis: null,
    papers: PAPERS.map((item) => ({ ...item })),
    summary: "sample",
    length: 150,
    style: "APA",
    mode: null,
    thread: [
      { role: "user", text: "summarize the papers in 150 words", tool: "summary", ok: true },
      { role: "litscout", text: SUMMARY_APA, tool: "summary", ok: true },
    ],
  };
}

function wait(milliseconds: number) {
  return new Promise((resolve) => setTimeout(resolve, milliseconds));
}

function demoReply(body: ChatBody, session: Session): { reply: string; tool: string } {
  switch (body.tool) {
    case "citations": {
      // The sample keeps APA-style entries; only the heading changes, which is enough to preview the card.
      const heading = body.style === "MLA" ? "Works Cited (MLA)" : body.style === "Chicago" ? "Bibliography (Chicago)" : "References (APA)";
      return { tool: "citations", reply: SUMMARY_APA.replace("References (APA)", heading) };
    }
    case "export":
      return { tool: "export", reply: `I saved your summary to /Users/you/ls/exports/${body.file_name ?? "summary.txt"} (98 words).` };
    case "add_doi":
      return body.add_anyway
        ? { tool: "add_doi", reply: "Added as number 7: Sample: A paper about something else (http://arxiv.org/abs/0000.00009v1)" }
        : { tool: "add_doi", reply: "Sample: A paper about something else does not seem to fit your question. It is about something else. I left it out." };
    case "rephrase":
      return { tool: "rephrase", reply: `I searched again with the new question: "${session.spoken} ${body.message}"` };
    case "summary":
      return { tool: "summary", reply: SUMMARY_APA };
    case "follow_up":
      return {
        tool: "follow_up",
        reply: `Compared papers:\nP1 = ranked paper 1: ${PAPERS[0].title}\nP2 = ranked paper 2: ${PAPERS[1].title}\n\n` +
          "Shared findings:\n- Snow hides what cameras rely on, so both papers add LiDAR. [P1:S1; P2:S1]\n\n" +
          "Key differences:\n- One finds lane boundaries, the other removes snow points. [P1:S2; P2:S2]",
      };
    default:
      return {
        tool: "none",
        reply: "Sorry, I can't do that. I can create a summary, manually add DOIs, rephrase or build upon " +
          "the question, change the citation format, or export your summary.",
      };
  }
}

export function demoSetup(state: DemoState): { api: Api; boot: Boot } {
  let session: Session | null = state === "results" ? sampleSession() : null;
  const empty = (): Session => ({ ...sampleSession(), papers: [], thread: [], summary: null, entries: [], reports: [] });

  const api: Api = {
    async getSession() {
      return { busy: state === "searching", session };
    },
    async research(body: ResearchBody) {
      if (state === "searching") return new Promise(() => {});   // stays in the searching state
      await wait(2200);
      if (state === "error") throw new ApiError(502, ERROR_TEXT);
      session = state === "empty" ? empty()
        : { ...sampleSession(), thread: [], mode: body.mode ?? null, analysis: body.mode === "compare" ? ANALYSIS : null };
      return { busy: false, session };
    },
    async clearSession() {
      session = null;
      return { busy: false, session };
    },
    async chat(body: ChatBody) {
      await wait(900);
      if (!session) throw new ApiError(409, "Ask a research question first.");
      const { reply, tool } = demoReply(body, session);
      session = {
        ...session,
        style: body.style ?? session.style,
        thread: [...session.thread,
          { role: "user", text: body.message, tool, ok: true },
          { role: "litscout", text: reply, tool, ok: true }],
      };
      return { reply, tool, session };
    },
  };

  const boot: Boot = {
    phase: state,
    session: state === "results" ? session : state === "empty" ? empty() : null,
    error: state === "error" ? ERROR_TEXT : null,
    question: state === "initial" ? "" : SPOKEN,
    papersText: state === "initial" ? "" : "10.48550/arXiv.0000.00002\n10.48550/arXiv.1706.03762\n10.48550/arXiv.2101.99999",
  };
  return { api, boot };
}
