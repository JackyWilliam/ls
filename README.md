# LitScout

**A literature-review assistant that runs entirely on your own computer.**

[![Watch the LitScout demo](docs/demo-thumbnail.png)](https://www.youtube.com/watch?v=DNDIsTU-Pgo)

You ask a research question, out loud or typed, filler words included. LitScout searches arXiv, reads the abstracts it finds, keeps the papers that really fit your question, ranks them, and tells you in plain words why each one is worth reading. Every statement about a paper comes from that paper's own abstract. Then you can keep talking to it: ask for a cited summary, compare papers, add a paper you found yourself, change the citation style, or save your summary to a file.

All language-model work runs locally with `llama3.2` through [Ollama](https://ollama.com). The only thing that leaves your computer is the search sent to arXiv.

## What LitScout does

**Finds and ranks papers**
- Cleans up a spoken question ("umm so like, how do self-driving cars, you know, see the road when it snows?") into a clear research question.
- Builds its own arXiv searches, and widens them when too few papers fit.
- Screens every paper against your question, so papers that only share a word with it are left out.
- Shows at least 5 papers, best match first. Each one has its arXiv link, why it fits, why it is worth reading (with a quote from the abstract as evidence), key points, and its task, data, method and results. A paper that fits only partly is labelled as a weaker match.

**Checks the papers you bring**
- You can give papers someone recommended to you, as DOIs or arXiv IDs. LitScout looks each one up on arXiv and tells you which case it is:
  - the paper is real and fits your question, so it is placed in the ranking;
  - the paper is real but does not fit, so it is left out, with the reason;
  - the DOI is broken and no paper exists;
  - arXiv did not answer, so the DOI could not be checked (this is never reported as "broken").
- If the title you were given does not match the real paper on arXiv, it tells you.
- It never shows a paper that does not exist, and never makes up a title, link or finding.

**Keeps the conversation going** (after the papers are shown)
- **Summary:** a short literature summary that answers your question using only the ranked papers, with citations. Ask for any length ("make it 300 words", "shorter").
- **Change the question:** "what about rain", "also include drones". The whole search runs again.
- **Follow-up questions:** compare papers, find agreements and differences, explain a paper, or find related papers.
- **Add a paper:** "add 10.48550/arXiv.1706.03762". It is checked and screened like any other paper.
- **Citation style:** switch the summary between APA, MLA and Chicago, with a reference list.
- **Export:** save the summary and its references to a text file. LitScout checks the spelling and shows the word count first.

LitScout can be used from the command line or in a web page. Both do the same work.

## Requirements

- Python 3.10 or newer
- [Ollama](https://ollama.com), running, with the `llama3.2` model
- An internet connection (for arXiv)
- For the web page only: Node.js 18 or newer

## Installation

```bash
# 1. Get the code
git clone https://github.com/JackyWilliam/ls.git
cd ls

# 2. Install the Python packages
pip install -r requirements.txt

# 3. Download the language model (once)
ollama pull llama3.2
```

For the web page, also run:

```bash
pip install -r requirements-web.txt
cd web
npm install
npm run build
cd ..
```

## Using LitScout from the command line

### 1. Write your question in a request file

A request is a small JSON file. `question` is your question as you said it; `papers` is optional and holds papers someone recommended to you.

```json
[
  {
    "question": "umm so like, how do self-driving cars, you know, see the road when it snows?",
    "papers": [
      "10.48550/arXiv.1706.03762",
      {"doi": "10.48550/arXiv.2101.99999", "title": "A paper my advisor told me about"}
    ]
  }
]
```

Each entry in `papers` can be a DOI, an arXiv ID, an arXiv link, or an object with a `doi` (and, if you have them, a `title` and `abstract`). `papers` can be empty (`[]`) or left out.

Ready-made examples are in [`data/requests/`](data/requests/): questions with no papers, with good DOIs, and with unrelated or broken DOIs.

### 2. Run it

```bash
python main.py data/requests/01_snow_driving.json
```

A search takes a few minutes. LitScout prints, in order:
1. the cleaned research question and the searches it sent to arXiv;
2. if you gave papers, what it found out about each one (fits, does not fit and why, broken, or not checked);
3. the ranked papers, each with its link, why it fits, why to read it, an evidence quote, key points, and its task, data, method and results.

### 3. Keep talking to it

When the papers are shown, a chat starts. Type what you want in your own words, for example:

| You type | LitScout |
|---|---|
| `summarize the papers` | writes a cited summary of the ranked papers (150 words by default) |
| `make it 300 words` / `make it shorter` | writes the summary again at that length |
| `what about rain` | adds this to your question and searches again |
| `compare papers 1 and 3` | compares the chosen papers: agreements, differences, gaps |
| `what does paper 2 mean?` | explains a paper from its abstract |
| `recommend related papers about drones` | searches for papers in that direction |
| `add 10.48550/arXiv.1706.03762` | checks the paper on arXiv, screens it, and adds it if it fits (if not, it says why and asks you) |
| `use MLA` / `change it to Chicago` | shows the summary in that citation style with a reference list |
| `export the summary as snow.txt` | checks spelling, shows the word count, and saves the file |

Type `quit` to stop.

### Optional: analyse several papers in the request

A request can also ask for a cross-paper analysis right after the ranking. Numbers are positions in the ranked list.

```json
{
  "question": "how does microplastic pollution affect the environment?",
  "follow_up": "What about marine environments?",
  "mode": "compare",
  "selected_papers": [1, 3, 4],
  "paper_groups": {"atmosphere": [1, 2], "marine": [3, 4]}
}
```

- `mode`: `"synthesis"` for one combined summary, or `"compare"` for a structured comparison.
- `selected_papers`: which ranked papers to use (by position, arXiv ID, DOI, or exact title).
- `paper_groups`: optional named groups of papers to compare against each other.
- `follow_up`: optional follow-up that LitScout combines with your question before it searches.

## Using LitScout in the web page

```bash
python web_server.py
```

Then open http://127.0.0.1:8000 in your browser (Ollama must be running). On the page you can search arXiv with an optional list of recommended papers, read the ranked papers and open each one's details, ask LitScout anything in the chat box, refine the question, add a paper, make a summary, switch its citation style, export it, and compare the papers you select. **New research** clears the page and starts over.

To preview the page without Ollama, open http://127.0.0.1:8000/?demo=results. It uses made-up sample papers and says so on the page.

In the web page, a paper you add that does not fit your question is left out at first, and the reply says why; the **Add it anyway** button under that reply adds it if you still want it. **Export** saves the file in the `exports/` folder of the project without asking first, and the reply gives the path and the word count.

## How it works

Each question goes through these steps. Every language-model step uses `llama3.2` on your computer.

1. **Clean the question:** filler words are removed (`llm/question.py`).
2. **Plan the search:** the question is turned into short arXiv queries (`llm/search.py`) and split into its main parts (`llm/ranker.py`).
3. **Check recommended papers:** each DOI is looked up on arXiv (`arxiv_api.py`); the title and abstract always come from arXiv, never from what you were told.
4. **Search arXiv:** results are collected, and the search is widened if too few papers fit.
5. **Screen:** each paper's abstract is checked against the question, first strictly, then loosely (`llm/screener.py`).
6. **Rank:** papers are ordered by how much of the question they cover.
7. **Describe:** each ranked paper is explained, summarised and broken into task, data, method and results, only from its own abstract (`llm/explainer.py`, `llm/summarizer.py`, `llm/details.py`).
8. **Chat:** a router reads each chat message with `ollama.chat` and picks the tool that handles it (`llm/router.py`, `llm/chat.py`, `llm/tools/`). Everything you talk to LitScout through uses `ollama.chat`: cleaning your question, and every answer you read in the chat (summaries, comparisons, explanations of a paper, and the refined question).

## Project structure

```
main.py              command-line entry point: search, screen, rank, describe, then chat
web_server.py        web page entry point (FastAPI), calls the same code as main.py
arxiv_api.py         arXiv search and DOI lookup (no language model)
llm/
  question.py        removes filler words from the spoken question
  search.py          writes the arXiv queries
  ranker.py          splits the question into parts and scores how much a paper covers
  screener.py        decides if a paper fits the question
  explainer.py       why a paper is worth reading, with an evidence quote
  summarizer.py      key points of one paper; synthesis and comparison of several
  details.py         task, data, method and results of a paper
  follow_up.py       understands follow-up questions about the results
  router.py          picks the chat tool for a message
  chat.py            the chat loop after the papers are shown
  tools/
    summary.py       cited summary of the ranked papers
    rephrase.py      combines a follow-up with the question
    add_doi.py       checks and adds a paper you give
    citations.py     APA, MLA and Chicago citations and reference lists
    export.py        spelling check, word count and saving to a file
web/                 the web page (React + TypeScript)
data/requests/       example request files
tests/               unit tests
```

## Running the tests

```bash
python -m unittest discover -s tests
```

The tests do not need Ollama or the internet: the language model and arXiv are replaced by fixed answers.