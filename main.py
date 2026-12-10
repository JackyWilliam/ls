"""LitScout: a literature-review assistant.

A researcher asks a research question out loud. LitScout searches arXiv, reads the abstracts it finds,
keeps the papers that fit the question, ranks them, and says in plain words why each one is worth reading.
It also checks the papers that someone recommended to the researcher: is each one real, and does it fit?

Run from the project folder:
    python3 main.py data/requests/01_snow_driving.json
The file holds a list of requests (or one request):
    [{"question": "umm so like, how do self-driving cars, you know, see the road when it snows?",
      "papers": ["10.48550/arXiv.1706.03762", {"doi": "10.48550/arXiv.2101.99999", "title": "..."}]}]
"papers" may be empty or left out. Ollama must be running, with the llama3.2 model.

Optional multi-paper fields:
    "follow_up": "What about marine environments?"
    "mode": "synthesis" or "compare"
    "selected_papers": [1, 3, "an arXiv ID, DOI, or exact title"]
    "paper_groups": {"atmosphere": [1, 2], "marine": [3, 4]}
Numbers refer to positions in the ranked results. Existing request files need no changes.

Who does what:
    arxiv_api.py        searches arXiv and looks up a DOI (no LLM)
    llm/question.py     takes the filler words out of the spoken question
    llm/search.py       turns the question into search queries
    llm/ranker.py       splits the question into parts and measures how much of it a paper covers
    llm/screener.py     decides if a paper fits the question
    llm/explainer.py, llm/summarizer.py, llm/details.py    describe a paper from its own abstract
    llm/chat.py         after the papers are shown, lets the researcher keep talking to LitScout
    llm/router.py       decides which chat tool a chat message asks for
    llm/tools/          one file per chat tool: rephrase, summary, add_doi, citations, export
"""
import difflib
import json
import re
import sys

import arxiv_api
from llm.chat import start_chat
from llm.details import extract
from llm.explainer import explain
from llm.follow_up import classify_follow_up
from llm.question import clean_question
from llm.ranker import coverage, part_weights, question_parts, total_score
from llm.screener import screen
from llm.search import build_queries
from llm.summarizer import compare_papers, summarize, summarize_papers

MIN_RANKED = 5      # the researcher is always shown at least this many papers
MAX_RANKED = 8      # and no more than this many from the search
PER_QUERY = 8       # papers taken from arXiv for one query
MAX_SCREENED = 30   # the screener reads at most this many new papers in one round

# The explainer is not told the question. When it was, it wrote the question into its explanation
# of every paper ("... when it snows"), also for papers that say nothing about it.
AUDIENCE = "a researcher from another field"

# The screener is strict when it is given criteria and loose when it is not. Both are used: see judge().
STRICT_CRITERIA = ("Include only papers whose own subject is what the research question asks about. "
                   "Exclude papers that only share a word with the question, such as a name or an acronym.")


def say(text=""):
    # flush=True shows each line at once. A run takes about a minute, and without it the
    # screen stays empty until the end when the output goes to a file or a pipe.
    print(text, flush=True)


def load_requests(path):
    """Reads the request file and returns a list of requests. Raises ValueError if the file can't be used."""
    try:
        with open(path, encoding="utf-8") as file:
            data = json.load(file)
    except FileNotFoundError:
        raise ValueError(f"There is no file {path}.")
    except json.JSONDecodeError as error:
        raise ValueError(f"{path} is not valid JSON: {error.msg}, on line {error.lineno}.")
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list):
        raise ValueError(f"{path} must hold a list of requests.")
    requests = []
    for request in data:
        if isinstance(request, dict) and isinstance(request.get("question"), str) and request["question"].strip():
            requests.append(request)
    if not requests:
        raise ValueError(f'{path} has no request with a "question".')
    return requests


def paper_key(paper):
    """Returns the arXiv ID of the paper without its version, so that v1 and v2 count as one paper."""
    return re.sub(r"v\d+$", "", paper["arxiv_id"]) or paper["link"]


def has_word(word, text):
    """True if the word starts a word of the text (so "fog" is found in "foggy")."""
    return re.search(r"\b" + re.escape(word), text) is not None


def match_score(paper, queries):
    """Returns how well the paper's own words match the search: a higher number is a better match."""
    title = paper["title"].lower()
    text = title + " " + paper["abstract"].lower()
    words = []
    score = 0
    for query in queries:
        # A paper that has every word of a query is what that query was written to find.
        if all(has_word(word, text) for word in query.split()):
            score += 2
        for word in query.split():
            if word not in words:
                words.append(word)
    for word in words:
        # A search word in the title says more than one somewhere in the abstract.
        if has_word(word, title):
            score += 1
    return score


def order_key(paper):
    """Papers that passed the strict screening come first, then by how well they cover the question."""
    return (paper.get("strict", False), paper["score"], paper["match"])


def ask_screener(paper, question, criteria):
    """Returns the screener's answer with the decision in small letters, or None if it gave no usable answer."""
    try:
        answer = screen(paper["numbered_abstract"], question, criteria)
    except ValueError:
        return None
    if not isinstance(answer, dict) or "decision" not in answer:
        return None
    return {"decision": str(answer["decision"]).strip().lower(), "reason": str(answer.get("reason", ""))}


def judge(paper, question, parts):
    """Checks the paper against the question, and writes the result into the paper."""
    names = [part["name"] for part in parts]
    paper["strengths"] = coverage(paper["title"], paper["abstract"], parts)
    covered = [name for name, strength in zip(names, paper["strengths"]) if strength > 0]
    missed = [name for name, strength in zip(names, paper["strengths"]) if strength == 0]
    # A paper fits when its own title and abstract are about the parts of the question. With three
    # parts, one may be missing: few papers cover everything, and two out of three is still worth reading.
    allowed_missing = 1 if len(parts) >= 3 else 0
    if paper.get("recommended") and len(parts) == 2:
        # A recommended paper gets one more chance: someone already judged it to be relevant, and its
        # authors may use other words than the ones the ranker listed. With one of two parts covered
        # it still goes to the screener. A paper from another field covers neither part.
        allowed_missing = 1
    if not covered or len(missed) > allowed_missing:
        paper["fits"] = False
        paper["reason"] = "Its title and abstract say nothing about " + ", ".join(missed) + "."
        return
    # The words alone can mislead: a word can have another meaning ("SNOW" as the name of a system).
    # So the screener reads the abstract. It has two ways of judging, and each one is wrong in its
    # own way: with criteria it is strict and says no to some papers that plainly fit (five times out
    # of five for "Big Bird: Transformers for Longer Sequences" on a question about transformers and
    # long documents); without criteria it is loose and says yes to papers that only share a word.
    # The strict answer is asked first. A paper that passes it is ranked ahead of the others.
    answer = ask_screener(paper, question, STRICT_CRITERIA)
    paper["strict"] = answer is not None and answer["decision"] == "include"
    if paper["strict"]:
        paper["fits"] = True
    elif paper.get("recommended") and not missed:
        # A recommended paper whose own title and abstract cover every part of the question is kept,
        # whatever the strict screening says: telling the researcher that a good paper does not fit
        # is the worse mistake. A paper from another field does not cover every part.
        paper["fits"] = True
    else:
        # A paper from the search that fails the strict screening is still shown if the loose
        # screening accepts it, but below the papers that passed the strict one.
        loose = ask_screener(paper, question, "")
        if answer is None and loose is None:
            # A paper that can't be judged is not shown as a good match.
            paper["fits"] = False
            paper["reason"] = "LitScout could not judge this paper."
            return
        paper["fits"] = loose is not None and loose["decision"] == "include"
        if loose is not None and not paper["fits"]:
            answer = loose
    if not paper["fits"]:
        paper["reason"] = answer["reason"] if answer and answer["reason"] else "The screener left it out."
    elif missed:
        paper["reason"] = "It covers " + ", ".join(covered) + ", but says nothing about " + ", ".join(missed) + "."
    else:
        paper["reason"] = "It covers every part of your question: " + ", ".join(covered) + "."


def judge_new(pool, question, parts, queries):
    """Screens the papers of the pool that have not been screened yet, best word match first."""
    new_papers = [paper for paper in pool.values() if "fits" not in paper]
    for paper in new_papers:
        paper["match"] = match_score(paper, queries)
    new_papers.sort(key=lambda paper: paper["match"], reverse=True)
    for paper in new_papers[:MAX_SCREENED]:
        judge(paper, question, parts)


def clean_query(query):
    """Returns the query as plain words in small letters."""
    # arxiv_api sends every word of a query to arXiv as it is. Punctuation, and a hyphen inside a
    # word ("self-driving"), make arXiv find nothing, so only letters and digits are kept.
    return " ".join(re.findall(r"[a-z0-9]+", query.lower()))


def collect(pool, queries, max_results):
    """Adds the papers that arXiv finds for the queries to the pool. Returns False if arXiv stopped answering."""
    for query in queries:
        try:
            papers = arxiv_api.search_arxiv(query, max_results)
        except arxiv_api.ArxivAPIError as error:
            # arxiv_api has already waited and tried again by itself. arXiv limits how many requests
            # one computer may send, so more searches now would only keep that limit on for longer:
            # the search stops here and the run goes on with the papers found so far.
            say(f'  arXiv search "{query}": no answer from arXiv ({error})')
            return False
        added = 0
        for paper in papers:
            if paper_key(paper) not in pool:
                pool[paper_key(paper)] = paper
                added += 1
        say(f'  arXiv search "{query}": {added} new papers')
    return True


def count_fitting(pool):
    return len([paper for paper in pool.values() if paper.get("fits")])


def part_queries(parts, queries):
    """Returns extra queries, made from the words of the parts of the question."""
    # The queries of the search tool are sometimes too wide ("large model"). A query that takes the
    # main word of every part asks for exactly the papers that cover the whole question.
    if len(parts) < 2:
        # The ranker could not split the question. Its longer words are then the only search there is.
        return [clean_query(" ".join(parts[0]["words"][:3]))] if parts and parts[0]["words"] and not queries else []
    firsts = [part["words"][0] for part in parts]
    extra = [" ".join(firsts), firsts[0] + " " + firsts[-1]]
    if len(parts[-1]["words"]) > 1:
        extra.append(firsts[0] + " " + parts[-1]["words"][1])
    new_queries = []
    for query in extra:
        query = clean_query(query)
        if query and query not in queries and query not in new_queries:
            new_queries.append(query)
    return new_queries


def search_queries(question):
    """Returns the queries of the search tool, or [] if the tool has none to give."""
    try:
        queries = build_queries(question)
    except (NotImplementedError, ValueError):
        # Without the search tool the run still goes on: part_queries() builds queries from the
        # parts of the question, so the researcher still gets papers.
        return []
    usable = []
    if isinstance(queries, list):
        for query in queries:
            if not isinstance(query, str):
                continue
            query = clean_query(query)
            # The search tool promises queries of two to four words. Now and then the LLM gives it a
            # whole sentence instead ("how do self driving cars see ..."). arXiv must find every word
            # of a query in a paper, so a sentence finds nothing, and such a query is left out.
            if 2 <= len(query.split()) <= 4 and query not in usable:
                usable.append(query)
    # The search tool is asked for three to five queries. Every query is one request to arXiv,
    # and arXiv turns requests away when they come too fast, so no more than five are used.
    return usable[:5]


def wider_queries(queries):
    """Returns shorter queries, for when the first search found too few papers that fit."""
    wider = []
    counts = {}
    for query in queries:
        words = query.split()
        # A query with fewer words finds more papers.
        if len(words) > 2 and " ".join(words[:2]) not in queries + wider:
            wider.append(" ".join(words[:2]))
        for word in words:
            counts[word] = counts.get(word, 0) + 1
    # The word that most queries share is the topic of the question. It is the widest search that
    # still stays on the topic, so it is tried last.
    if counts:
        topic = max(counts, key=counts.get)
        if topic not in queries + wider:
            wider.append(topic)
    return wider


def check_citations(entries, question, parts, pool):
    """Checks each paper that was recommended to the researcher. Returns one report (a dict) for each."""
    reports = []
    if not isinstance(entries, list):
        entries = []
    for entry in entries:
        given_title = ""
        doi = entry
        if isinstance(entry, dict):
            doi = entry.get("doi")
            given_title = entry.get("title") if isinstance(entry.get("title"), str) else ""
        report = {"given": str(doi), "status": "", "note": "", "paper": None}
        reports.append(report)
        arxiv_id = arxiv_api.extract_arxiv_id(doi)
        if not arxiv_id:
            report["status"] = "broken"
            report["note"] = "This is not an arXiv DOI, so there is no paper to find. The DOI is broken."
            continue
        try:
            paper = arxiv_api.verify_doi(doi)
        except arxiv_api.ArxivAPIError:
            # "No answer" is not "no paper": saying broken here could call a real paper fake.
            report["status"] = "unchecked"
            report["note"] = "arXiv did not answer, so this DOI could not be checked. Please try again later."
            continue
        if paper is None:
            report["status"] = "broken"
            report["note"] = f"arXiv has no paper with the ID {arxiv_id}. The DOI is broken: no paper exists."
            continue
        # The title and the abstract always come from arXiv: what the researcher was told may be wrong.
        if given_title:
            alike = difflib.SequenceMatcher(None, given_title.lower(), paper["title"].lower()).ratio()
            if alike < 0.6:
                report["note"] = f'The title you were given ("{given_title}") is not the title of this paper on arXiv. '
        paper = pool.setdefault(paper_key(paper), paper)
        paper["recommended"] = True
        if "fits" not in paper:
            judge(paper, question, parts)
        report["paper"] = paper
        report["status"] = "fits" if paper["fits"] else "unfit"
    return reports


def rank(pool, queries):
    """Returns the papers to show, best match first: the ones that fit, filled up to MIN_RANKED if needed."""
    judged = [paper for paper in pool.values() if "fits" in paper]
    weights = part_weights([paper["strengths"] for paper in judged])
    for paper in judged:
        paper["match"] = match_score(paper, queries)
        paper["score"] = total_score(paper["strengths"], weights)
    fitting = sorted([paper for paper in judged if paper["fits"]], key=order_key, reverse=True)
    shown = fitting[:MAX_RANKED]
    # A recommended paper that fits always goes into the ranking, also when it is below the cut.
    for paper in fitting[MAX_RANKED:]:
        if paper.get("recommended"):
            shown.append(paper)
    if len(shown) < MIN_RANKED:
        # Too few papers fit. The closest of the others fill the list, and each one is marked as a
        # weaker match so the researcher knows the difference.
        others = sorted([paper for paper in judged if not paper["fits"] and not paper.get("recommended")],
                        key=order_key, reverse=True)
        for paper in others[:MIN_RANKED - len(shown)]:
            paper["weaker"] = True
            shown.append(paper)
    return shown


def describe(position, paper):
    """Prints one ranked paper. Every statement about the paper is made from its own abstract.

    Returns what it printed about the paper, so a caller other than the terminal (the web page) can
    show it too: {"explanation", "quote", "key_points", "details"}. A part a tool could not make is None.
    """
    description = {"explanation": None, "quote": None, "key_points": None, "details": None}
    paper_text = paper["numbered_abstract"]
    say(f"\n{position}. {paper['title']}")
    say(f"   Link: {paper['link']}")
    if paper.get("recommended"):
        say("   This paper was recommended to you.")
    if paper.get("weaker"):
        say(f"   Weaker match: {paper['reason']}")
    else:
        say(f"   Why it fits: {paper['reason']}")
    # Each tool is tried on its own: if one of them fails on this paper, the others are still shown.
    # A tool can fail in two ways, by raising ValueError or by returning nothing, so both are checked.
    try:
        explained = explain(paper_text, AUDIENCE)
    except ValueError:
        explained = None
    if isinstance(explained, dict) and explained.get("explanation") and explained.get("quote"):
        say(f"   Why read it: {explained['explanation']}")
        say(f'   Evidence from the abstract: "{explained["quote"]}"')
        description["explanation"] = explained["explanation"]
        description["quote"] = explained["quote"]
    try:
        summary = summarize(paper_text)
    except ValueError:
        summary = None
    if isinstance(summary, str) and summary.strip():
        say("   Key points:")
        for line in summary.splitlines():
            say("   " + line)
        description["key_points"] = summary
    try:
        details = extract(paper_text)
    except ValueError:
        details = None
    if isinstance(details, dict):
        shown_details = {}
        for key in ["task", "data", "method", "results"]:
            if isinstance(details.get(key), dict) and details[key].get("value"):
                say(f"   {key.capitalize()}: {details[key]['value']}")
                shown_details[key] = {"value": details[key]["value"], "quote": details[key].get("quote", "")}
        # Only the details that were printed: one with no value is left out, as on the screen.
        description["details"] = shown_details or None
    return description


def report_summary(report, shown):
    """One recommended-paper check as plain data: what the PAPERS RECOMMENDED TO YOU part prints about it."""
    paper = report["paper"]
    # A report keeps the paper itself; only what is printed about it is copied, so the result can be sent as JSON.
    return {
        "given": report["given"],
        "status": report["status"],     # "fits", "unfit", "broken" or "unchecked"
        "note": report["note"],
        "title": paper["title"] if paper else None,
        "link": paper["link"] if paper else None,
        "position": shown.index(paper) + 1 if report["status"] == "fits" else None,
        "reason": paper.get("reason") if report["status"] == "unfit" else None,
    }


def choose_papers(ranked, choices):
    """Select ranked papers by one-based position, arXiv ID, DOI, or exact title."""
    if choices is None:
        return list(ranked)
    if not isinstance(choices, list):
        raise ValueError('"selected_papers" must be a list')
    selected = []
    for choice in choices:
        paper = None
        if isinstance(choice, int) or (isinstance(choice, str) and choice.strip().isdigit()):
            position = int(choice)
            if 1 <= position <= len(ranked):
                paper = ranked[position - 1]
        elif isinstance(choice, str):
            wanted = choice.strip().lower()
            for candidate in ranked:
                identifiers = (candidate.get("arxiv_id", ""), candidate.get("doi", ""), candidate.get("title", ""))
                if wanted in [str(identifier).strip().lower() for identifier in identifiers]:
                    paper = candidate
                    break
        if paper is not None and paper not in selected:
            selected.append(paper)
    return selected


def analysis_selection(ranked, request):
    """Return selected papers and group positions relative to that selected list."""
    groups = request.get("paper_groups")
    if not isinstance(groups, dict) or not groups:
        return choose_papers(ranked, request.get("selected_papers")), None

    selected = []
    grouped_papers = {}
    for name, choices in groups.items():
        members = choose_papers(ranked, choices)
        if members:
            grouped_papers[str(name)] = members
            for paper in members:
                if paper not in selected:
                    selected.append(paper)
    normalized_groups = {
        name: [selected.index(paper) + 1 for paper in members]
        for name, members in grouped_papers.items()
    }
    return selected, normalized_groups


def answer_request(request):
    spoken = " ".join(request["question"].split())
    say("=" * 78)
    say(f"You asked: {spoken}")
    question = clean_question(spoken)
    follow_up_result = None
    follow_up = request.get("follow_up")
    if isinstance(follow_up, str) and follow_up.strip():
        try:
            follow_up_result = classify_follow_up(question, follow_up)
        except ValueError:
            follow_up_result = None
        if follow_up_result:
            say(f"Follow-up intent: {follow_up_result['intent']}")
            say(f"Connection: {follow_up_result['relationship']}")
            question = follow_up_result["new_question"]
    say(f"Research question: {question}")
    parts = question_parts(question)
    for part in parts:
        say(f"Part of the question: {part['name']} (words: {', '.join(part['words'])})")
    tool_queries = search_queries(question)
    extra_queries = part_queries(parts, tool_queries)
    queries = tool_queries + extra_queries
    say(f"Search queries: {tool_queries}")

    pool = {}
    entries = request.get("papers") or []
    if entries:
        say("\nChecking the papers that were recommended to you ...")
    reports = check_citations(entries, question, parts, pool)

    say("\nSearching arXiv ...")
    recommended = len(pool)
    arxiv_is_answering = collect(pool, tool_queries, PER_QUERY)
    judge_new(pool, question, parts, queries)
    # The extra queries are sent only when the search tool's own queries did not bring in enough
    # papers that fit: every search is slow, and arXiv limits how many may be sent.
    if arxiv_is_answering and count_fitting(pool) < MIN_RANKED:
        arxiv_is_answering = collect(pool, extra_queries, PER_QUERY)
        judge_new(pool, question, parts, queries)
    for query in wider_queries(queries):
        if not arxiv_is_answering or count_fitting(pool) >= MIN_RANKED:
            break
        # A wider search brings in more papers of other subjects, so more of them are read.
        arxiv_is_answering = collect(pool, [query], PER_QUERY * 2)
        judge_new(pool, question, parts, queries)
    if not arxiv_is_answering and len(pool) == recommended:
        # Not one search was answered. "No papers were found" would be untrue, so the run stops.
        raise ConnectionError("arXiv is not answering searches right now. It may be limiting requests: "
                              "wait a few minutes and try again.")

    shown = rank(pool, queries)

    if reports:
        say("\nPAPERS RECOMMENDED TO YOU")
        for report in reports:
            paper = report["paper"]
            say(f"\n- {report['given']}")
            if report["status"] in ("broken", "unchecked"):
                say("  " + report["note"])
            elif report["status"] == "fits":
                say(f"  Real paper: {paper['title']} ({paper['link']})")
                say(f"  {report['note']}It fits your question, so it is in the ranking below as number {shown.index(paper) + 1}.")
            else:
                say(f"  Real paper: {paper['title']} ({paper['link']})")
                say(f"  {report['note']}It does not fit your question, so it is left out. {paper['reason']}")

    say("\nRANKED PAPERS (best match first)")
    if not arxiv_is_answering:
        say("Note: arXiv stopped answering during the search, so this list comes from fewer searches than planned.")
    if not shown:
        say("No papers were found on arXiv for this question.")
    for position, paper in enumerate(shown, start=1):
        paper["description"] = describe(position, paper)

    mode = str(request.get("mode", "")).strip().lower()
    if not mode and request.get("selected_papers") is not None:
        mode = "compare"
    if not mode and follow_up_result and follow_up_result["intent"] == "compare":
        mode = "compare"
    analysis_result = None
    if mode in ("synthesis", "multi_summary", "compare", "cross_analysis"):
        # What was printed below is also returned, so the web page can show the analysis or why there is none.
        analysis_result = {"mode": mode, "heading": None, "text": None, "error": None}
        selected, groups = analysis_selection(shown, request)
        if len(selected) < 2:
            say("\nCross-paper analysis needs at least two valid selected papers.")
            analysis_result["error"] = "Cross-paper analysis needs at least two valid selected papers."
        else:
            try:
                if mode in ("synthesis", "multi_summary"):
                    analysis = summarize_papers(question, selected)
                    heading = "MULTI-PAPER SYNTHESIS"
                else:
                    analysis = compare_papers(question, selected, groups)
                    heading = "CROSS-PAPER ANALYSIS"
            except ValueError as error:
                say(f"\nThe selected papers could not be analyzed together: {error}")
                analysis_result["error"] = f"The selected papers could not be analyzed together: {error}"
            else:
                say(f"\n{heading} (based on the selected abstracts)")
                for line in analysis.splitlines():
                    say(line)
                analysis_result["heading"] = heading
                analysis_result["text"] = analysis
    say()

    # Everything the chat needs to carry on from here. The chat tools read and change this dict.
    return {
        "spoken": spoken,       # the question as the researcher said it (filler words and all)
        "question": question,   # the cleaned research question
        "entries": entries,     # the DOIs the researcher gave us (the chat can add more)
        "papers": shown,        # the ranked papers, best match first; each has the "description" printed for it
        # What was printed about this search, for a caller that is not the terminal (the web page):
        "reports": [report_summary(report, shown) for report in reports],   # the recommended papers, checked
        "arxiv_complete": arxiv_is_answering,   # False: arXiv stopped answering, the list is from fewer searches
        "analysis": analysis_result,            # the comparison or synthesis that was asked for, or None
    }


def main():
    # Titles on arXiv have letters and symbols that a Windows terminal can't always print.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    paths = sys.argv[1:]
    if not paths:
        paths = [input("Path to the request file (JSON): ").strip()]
    for path in paths:
        try:
            requests = load_requests(path)
        except ValueError as error:
            say(str(error))
            continue
        for request in requests:
            try:
                state = answer_request(request)
                # Once the papers are shown, the researcher can keep talking to LitScout:
                # ask for a summary, change the question, add a DOI, or change the citation style.
                # answer_request is handed to the chat so the "rephrase" tool can run the search again.
                start_chat(state, answer_request)
            except ValueError as error:
                say(f"Sorry, that did not work. Please try again. {error}")
            except (ConnectionError, arxiv_api.ArxivAPIError) as error:
                say(f"Sorry, arXiv or Ollama could not be reached. {error}")


if __name__ == "__main__":
    main()
