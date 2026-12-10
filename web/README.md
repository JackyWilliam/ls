# LitScout in the browser

A one-page interface for the same LitScout that `main.py` runs. It calls the existing research and chat
code through `web_server.py`; it adds no research logic. Design and known gaps: [DESIGN.md](DESIGN.md).
`python3 main.py <file>` keeps working exactly as before.

## Run it

You need Python 3.10+, Node 18+, and Ollama with the `llama3.2` model running (as for `main.py`).

```bash
# once, from the project folder
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt -r requirements-web.txt   # Windows: .venv\Scripts\pip
ollama pull llama3.2
cd web && npm install && npm run build && cd ..

# every time
.venv/bin/python web_server.py                                      # Windows: .venv\Scripts\python web_server.py
```

Then open http://127.0.0.1:8000. (`.venv/bin/uvicorn web_server:app` works too; it does not print the
"page not built" reminder.)

A search takes a few minutes (about four on a laptop), and the page waits on one open request for that
long. This works in Chrome; very slow searches in browsers with a shorter response timeout have not
been tested.

- **Preview without Ollama:** open http://127.0.0.1:8000/?demo=results (also `initial`, `searching`,
  `empty`, `error`). It uses made-up sample papers and says so on the page.
- **Working on the page:** keep `web_server.py` running and run `npm run dev` in `web/`; Vite serves the
  page with live reload and passes `/api` calls to the server.
- **Tests:** `.venv/bin/python -m unittest discover -s tests` (the web tests are skipped where FastAPI
  is not installed).

## What the page can do

| On the page | Code it runs |
|---|---|
| Search arXiv | `main.answer_request({"question", "papers"})` |
| Ask LitScout (free text) | `llm.router.route`, then `llm.chat.run_tool`, as in the command-line chat |
| Refine the question | `run_tool` with the `rephrase` tool |
| Add a paper (and "Add it anyway" when it does not fit) | `run_tool` with `add_doi` |
| Summary | `run_tool` with `summary` |
| Citation style menu (on the summary) | `run_tool` with `citations` |
| Export .txt (on the summary) | `run_tool` with `export`, the file name you type, saved in `exports/` |
| Compare (ticked papers) | `run_tool` with `follow_up` and "compare papers 1 and 3", as in the command-line chat |
| New research | clears the server's session; LitScout keeps no history |

Everything the command line prints about a search is also returned by `main.answer_request` (paper
descriptions, recommended-paper checks, the comparison) and shown on the page.
