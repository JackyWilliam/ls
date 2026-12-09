# LitScout web interface: design

Status: draft for approval, 2026-12-09. Branch `feature/web-ui`, based on `main@d3dff2c`.

## Why

LitScout works today as a command-line program (`main.py` plus the chat in `llm/chat.py`). For the
course demo and video the team wants the same program in a browser: one page, built around one
current research question, that looks and feels like an app.

## Goals

- One page where a researcher asks a question (with optional recommended arXiv papers), reads the
  ranked papers, opens one paper's details, and carries on with the chat tools that exist today.
- Every action on the page calls the code that already exists. The page adds no new research logic.
- The page shows five clear states: before the first search, searching, results, no results, error.
- A demo mode with clearly labelled sample data, so the page can be previewed without Ollama.

## Non-goals

- No history of past questions, no database, no accounts, no background jobs or polling.
- No new research features (nothing the CLI cannot do).

## Anti-goals (a failure even if the page works)

- `python3 main.py <file>` behaves differently in any way. Grading runs `main.py`, so no file that
  `main.py` imports is changed.
- The web layer quietly patches over a problem in the team's code. If the existing code does not
  return something, or does something wrong, the page shows exactly that. Those problems go to the
  team meeting, not into a workaround (see "Known gaps").

## Constraints

- Ollama with `llama3.2` must be running for real use, as for the CLI. A full search takes a few
  minutes (about four on a laptop with `llama3.2`).
- Local, single user: one browser tab talking to one Python process on the same computer.
- Commits go in under the repository owner's GitHub account, without AI co-author lines.

## Approaches considered

| Approach | Trade-off | Decision |
|---|---|---|
| Plain HTML/CSS/JS served by FastAPI | No Node toolchain, but page state (selection, style, per-area loading/errors) is hand-wired | Not chosen |
| React + TypeScript + Vite, with a thin FastAPI adapter | Cleaner component and state structure, typed contract with the backend; needs Node to build | **Chosen by the project owner** |

## Architecture

```
browser (React, web/src)  --HTTP JSON-->  web_server.py (FastAPI)  --calls-->  main.answer_request
                                                                     --calls-->  llm.router.route, llm.chat.run_tool
```

- `web_server.py` (new, repository root) holds the HTTP adapter and serves the built page from
  `web/dist`. It imports `main`, `llm.router` and `llm.chat`; it changes none of them.
- `web/` (new) holds the React app. `web/node_modules` and `web/dist` are not committed.
- `requirements-web.txt` (new) lists `fastapi` and `uvicorn`, so `requirements.txt` stays as it is.

### Session

One session in memory, the same dict the CLI passes around: `answer_request` returns
`spoken`, `question`, `entries`, `papers`; the adapter then sets `summary = None`, `length = 150`,
`style = "APA"` and an empty chat `history`, exactly as `start_chat` does before its loop.
Only one request runs at a time; a second one gets HTTP 409.

The session sent to the page holds `spoken`, `question`, `entries`, `papers`, `summary`, `length`,
`style` and `thread`. `thread` is the list of chat turns shown on the page
(`{role: "user" | "litscout", text, tool, ok}`), kept on the server so a page reload keeps it.
`history` (the router's `ollama.chat` messages) stays on the server.

A new search clears the session when it starts. If it fails, the page shows the error and the session
stays empty, so a reload after a failed search shows the initial state. A chat action that fails keeps
the session as it was (the chat tools already return their own error text without changing it).

Every chat turn is added to `history` and `thread`, also when a button picked the tool, so later
free-text messages ("make it shorter") still have their context. For a button the user's turn is the
message the researcher would have typed: "summarize the papers in 150 words", "use MLA",
"export the summary", "add 10.48550/arXiv.1706.03762", or the typed refinement for `rephrase`.
That same text is the `message` passed to `run_tool`.

### No one types at the server

`add_doi` and `export_summary` ask the researcher with `input()` in the command line. Since 2026-12-09
(changed with the project owner's permission) they take an optional argument instead, which only the
page passes, so the command line still asks as before:

- `add_doi(..., add_anyway=False)` leaves a paper that does not fit out and says why; the page then
  offers "Add it anyway", which sends the same message with `add_anyway=True`.
- `export_summary(..., confirmed=True)` saves without asking (the Save button was the choice) and says
  how many words were saved and whether typos were fixed. The page saves into the project's `exports/`
  folder (ignored by git), with the file name typed on the summary card.

The server still reads standard input from `/dev/null`, so no other `input()` can block it.

### HTTP endpoints

| Endpoint | Body | Calls | Returns |
|---|---|---|---|
| `POST /api/research` | `question` (text), `papers` (list of DOIs, arXiv IDs or links), optional `mode` and `selected_papers` | `main.answer_request({...})`, then the chat defaults above | the session |
| `POST /api/chat` | `message`, optional `tool` (`rephrase`, `summary`, `add_doi`, `citations`, `export`), `length`, `style` | without `tool`: `route(message, history, length)`; then `run_tool(choice, message, session, answer_request)` | `reply`, the tool used, the session |
| `GET /api/session` | none | none | the session, or empty (so a page reload keeps the results) |
| `DELETE /api/session` | none | the adapter's own reset | empty session ("New research": the old research is gone, also after a reload) |

With `tool` given, the adapter builds the same `choice` dict the router returns (`tool`, `length`,
`style`, `file_name: None`, `directory: None`) and calls `run_tool`. Without it, the message goes
through the router like a typed chat message.

Errors follow `main.main()`: `ValueError` -> 422 with "Sorry, that did not work. Please try again. …";
`ConnectionError` and `ArxivAPIError` -> 502 with "Sorry, arXiv or Ollama could not be reached. …".
Anything else -> 500 with the exception type and message (the CLI would crash with a traceback).

A paper is sent as the dict the code holds (`title`, `link`, `doi`, `arxiv_id`, `authors`, `year`,
`abstract`, `numbered_abstract`, `fits`, `reason`, `recommended`, `weaker`, ...), plus its position.

## The page

A conversation, like ChatGPT or TXYZ (chosen by the project owner on 2026-12-09; it replaces the
earlier three-area workspace, with the same content in each part).

- **Home:** a large centred prompt box with the examples under it.
- **After asking:** one centred column. The researcher's question is a message on the right; LitScout's
  answer below it holds the ranked papers. Every chat turn follows underneath, newest last.
- **Composer:** fixed at the bottom, with the follow-up actions as buttons just above the text box.
- **Paper panel:** clicking a paper opens it in a panel that slides in from the right (a full-screen
  sheet on phones).
- "New research" in the top bar ends the current research, on the server too, and goes back to the home
  prompt. There is no history, as in the command line (decided by the project owner on 2026-12-09). The
  LitScout name in the top bar is not a link. Narrow screens down to 320 px work.

1. **Ask** (home prompt). Question box and a list of optional recommended papers (DOI, arXiv ID or link). Three
   examples copied into the front end from `data/requests` (no DOIs: `01_snow_driving`; good DOIs:
   `07_diffusion_good_dois`; unrelated and broken: `09_snow_unrelated_and_broken`) fill the question
   and the paper list with one click; a paper given as `{doi, title}` contributes its `doi`.
   Submit runs `/api/research`.
2. **Results** (LitScout's first answer). "You asked" (spoken) and "Research question" (cleaned). Each ranked paper: position,
   title, authors and year, arXiv link, "Recommended to you" when `recommended`, "Weaker match" when
   `weaker`, and the reason ("Why it fits" or "Weaker match"). A checkbox per paper selects it for
   comparison. Clicking a paper opens the paper panel: link, DOI, reason and the numbered abstract
   ([S1], [S2], ...), plus what the CLI prints per paper: why read it with its evidence quote (the quoted
   sentence is highlighted in the abstract), the key points with their sentence labels, and task / data /
   method / results. These come from `paper["description"]`, which `main.py` returns since 2026-12-09.
   **Recommended papers:** one row per paper the researcher gave, from `reports`: in the ranking (with a
   link to that paper), real but left out with the reason, broken, or not checked. When arXiv stopped
   answering during the search (`arxiv_complete` false), the answer says so.
3. **Continue research** (the turns under the answer, sent from the bottom composer):
   - free text "Ask LitScout" -> router, as in the CLI chat;
   - Refine question -> `rephrase` (runs the search again; the list updates);
   - Add paper -> `add_doi`;
   - Summary with a word count (default 150) -> `summary`;
   - Citation style APA / MLA / Chicago -> `citations`, from a menu on the summary card; the card is
     rewritten in place and the chat shows a one-line note instead of the whole summary again;
   - Export -> `export` with a file name typed on the summary card (the router also accepts one);
   - Copy buttons on every reply, on the summary and on each reference (browser only, no backend call);
   - Compare selected (two or more ticked) -> the chat's `follow_up` tool with the message
     "compare papers 1 and 3" (the ticked papers' current ranks). Since `634a0c5` the CLI chat compares
     papers of the current ranking this way, without a new search; the reply lists P1, P2 ... as ranked
     papers and the shared findings, differences, methods and gaps with their evidence. (The older
     request-start `mode: "compare"` still works through `/api/research` and is shown from `analysis`,
     but the page no longer uses it: it reran the search and often lost the selected papers.)
   - A summary card is active (style menu, export) only while the server still holds that summary: a
     new search from the chat clears it, so older cards become read-only.

### States

| State | What the page shows |
|---|---|
| Initial | Home prompt with example questions |
| Searching | The question as a message; LitScout's answer shows a working indicator, elapsed time and the steps the CLI goes through (not live progress: the backend reports none); composer locked |
| Results | The answer holds the ranked papers |
| No results | The answer is the CLI's own sentence: "No papers were found on arXiv for this question." |
| Error | The answer is the backend's message, with "Try again" (same inputs) and "Edit question" |

Each follow-up action has its own pending (typing indicator) and error state in the conversation.

### Demo mode

`?demo=initial|searching|results|empty|error` switches the API client to sample data, shows a
"Sample data" banner and a state switcher. Real use never shows it.

### Look

Apple-like, as chosen by the project owner (references: TXYZ, ChatGPT, Apple). White page with light
grey panels (#f5f5f7), near-black text (#1d1d1f), grey secondary text, one blue accent (#0071e3), the
system font (SF Pro on a Mac), large rounded cards with very soft shadows, and a translucent top bar.
Light theme only for now. A part a tool could not make for one paper is a quiet grey line.
No middle dot ("·") is used as a separator anywhere on the page.

## Known gaps (for the team meeting; the page shows them as they are)

1. Fixed on 2026-12-09 in `main.py` (the project owner's part): `describe()` returns what it prints, and
   `answer_request` also returns `reports`, `arxiv_complete` and `analysis`. The command line prints
   exactly what it printed before (checked byte for byte on fixed test data).
2. (Merged into 1.)
3. Compare and synthesis run only at the start of a request (`mode`) and rerun the search, whose
   LLM-written queries change each run, so the selected papers are often no longer ranked and there is
   no analysis. Their `[P1:S2]` citations cannot be turned into APA / MLA / Chicago. The chat summary
   always covers all ranked papers, not a selection.
4. `add_doi` and `export_summary` ask questions with `input()`, so from the web an unfit paper can
   never be added and export always saves `summary.txt` on the server.
5. No progress events during a search.

## Testing

- Python: `unittest` tests for `web_server.py` with `answer_request`, `route` and `run_tool` patched,
  like the existing tests. Existing tests must still pass.
- Front end: TypeScript check and production build; browser check of all five states in demo mode,
  desktop and 320 px.
- End to end: the same question through the CLI and the page, comparing ranked papers and chat
  replies. Needs Ollama with `llama3.2` on the test machine.

## Delivery

Work is committed on `feature/web-ui` (from `main@d3dff2c`) in small commits. Nothing is pushed to the
team repository without the owner's OK.

## Calls made while writing this design (check these)

- Examples are copied into the front end, not served by a new endpoint: three files, and copying
  keeps the API at three endpoints.
- Compare resends `spoken` and the session `entries`, the same inputs `rephrase` uses.
- A new search clears the session first; a failed search leaves it empty.
- Button actions are written into the chat history as the sentence a researcher would type.
- The server reads standard input from `/dev/null` (see "No one types at the server").

## Left to the builder

Component structure, styling details, copy, port numbers, Vite proxy setup, test layout.
