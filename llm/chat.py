"""Chat: after the ranked papers are shown, the researcher can keep talking to LitScout.

Function: start_chat(state, research)

Input:
    state (dict): what main.py found. It has "spoken", "question", "entries" and "papers" (see answer_request).
                  The chat adds "summary", "length" and "style" to it.
    research (function): main.answer_request. The rephrase tool calls it to run the whole search again.

How one turn of the chat works:
    1. The researcher types a message, e.g. "what about rain" or "make it 300 words".
    2. The router (llm/router.py) uses ollama.chat to decide which tool the message asks for.
    3. That tool (llm/tools/...) does the work, and the chat prints its answer.
Type "quit" (or press Ctrl+D / Ctrl+Z) to leave the chat.
"""
import arxiv_api
from llm.router import route
from llm.tools.add_doi import add_doi
from llm.tools.citations import format_citations
from llm.tools.export import export_summary
from llm.tools.rephrase import rephrase
from llm.tools.summary import summarize_papers

# What LitScout says when the router finds no tool for the message.
CANT_DO = ("Sorry, I can't do that. I can create a summary, manually add DOIs, "
           "rephrase or build upon the question, change the citation format, or export your summary.")

DEFAULT_LENGTH = 150   # words in a summary when the researcher has not asked for another length

QUIT_WORDS = ["quit", "exit", "bye", "q"]


def start_chat(state, research):
    # The defaults: a 150-word summary in APA style. The summary itself is only made when asked for.
    state["summary"] = None
    state["length"] = DEFAULT_LENGTH
    state["style"] = "APA"

    # The chat history is kept as ollama.chat messages, so the router can understand follow-ups.
    history = []

    print("\nYou can now ask me for more: a summary, a different question, a DOI to add, a citation style,")
    print("or saving the summary to a file.")
    print('Type "quit" to stop.')

    while True:
        # input() fails with EOFError when there is no one typing (for example, when the program is
        # run with its input coming from a file). That simply ends the chat.
        try:
            message = input("\nYou: ").strip()
        except EOFError:
            break
        if not message:
            continue
        if message.lower() in QUIT_WORDS:
            break

        choice = route(message, history, state["length"])
        reply = run_tool(choice, message, state, research)
        print("\nLitScout: " + reply, flush=True)

        # Remember this turn for the next one.
        history.append({"role": "user", "content": message})
        history.append({"role": "assistant", "content": reply})


def show_papers(papers):
    """Returns the top papers as a short numbered list: title and link, plus a note on papers the researcher added."""
    lines = ["Your top papers now:"]
    for number, paper in enumerate(papers, start=1):
        note = "  (added by you)" if paper.get("recommended") else ""
        lines.append(f"  {number}. {paper['title']}{note}\n     {paper['link']}")
    return "\n".join(lines)


def run_tool(choice, message, state, research):
    """Runs the tool the router chose, and returns what to say to the researcher."""
    tool = choice["tool"]
    # A style named in the message ("make it 300 words in MLA") is used by both summary and citations.
    # No style named (None) keeps the style the summary has now.
    if choice["style"]:
        state["style"] = choice["style"]
    try:
        if tool == "rephrase":
            return use_rephrase(message, state, research)
        if tool == "summary":
            state["length"] = choice["length"]
            return use_summary(state)
        if tool == "citations":
            return use_citations(state)
        if tool == "add_doi":
            return use_add_doi(message, state)
        if tool == "export":
            return use_export(choice, state)
    except NotImplementedError:
        # A tool whose code has not been written yet (marked TODO) ends up here.
        return f"The {tool} tool has not been built yet."
    except (ValueError, ConnectionError, arxiv_api.ArxivAPIError) as error:
        # The LLM gave no usable answer, or arXiv / Ollama could not be reached.
        return f"Sorry, that did not work. Please try again. ({error})"
    except OSError as error:
        # The file could not be saved: e.g. a folder we may not write to, or a name with characters
        # that are not allowed in file names.
        return f"Sorry, I could not save the file. ({error})"
    return CANT_DO


def use_rephrase(message, state, research):
    # Add the follow-up to the question as it was first spoken, then do every step again
    # (clean the question, search arXiv, screen, rank) by calling main.answer_request.
    new_question = rephrase(state["spoken"], message)
    new_state = research({"question": new_question, "papers": state["entries"]})
    state.update(new_state)
    state["summary"] = None   # the old summary was about the old papers
    # The search above printed every paper in detail. The short list repeats them at the end, so the
    # researcher sees the new top papers right next to the chat.
    return f'I searched again with the new question: "{new_question}"\n\n' + show_papers(state["papers"])


def use_summary(state):
    # The summary keeps its generic [1], [2] citations, so the style can be changed later without
    # writing the summary again. What the researcher sees is the summary in the current style.
    state["summary"] = summarize_papers(state["question"], state["papers"], state["length"])
    return format_citations(state["summary"], state["papers"], state["style"])


def use_citations(state):
    # The citations need a summary to work on. If there is none yet, one is made first.
    if state["summary"] is None:
        state["summary"] = summarize_papers(state["question"], state["papers"], state["length"])
    return format_citations(state["summary"], state["papers"], state["style"])


def use_export(choice, state):
    # The export tool needs a summary. If none has been made yet, a default-length summary is made first.
    if state["summary"] is None:
        state["length"] = DEFAULT_LENGTH
        state["summary"] = summarize_papers(state["question"], state["papers"], state["length"])
    # The file holds the summary in its current citation style, with its list of references.
    text = format_citations(state["summary"], state["papers"], state["style"])
    # file_name and directory are None when the message did not give them: the tool then asks for
    # the file name, and saves in the folder the program was started from.
    return export_summary(text, choice["file_name"], choice["directory"])


def use_add_doi(message, state):
    count_before = len(state["papers"])
    reply = add_doi(message, state["question"], state["papers"])
    if len(state["papers"]) > count_before:
        # The paper was added. Its DOI is also kept in "entries", so it is checked again if the
        # question is rephrased and the search runs again.
        state["entries"] = list(state["entries"]) + [state["papers"][-1]["doi"]]
        # Show the whole list, so the researcher can see where the new paper is.
        reply += "\n\n" + show_papers(state["papers"])
        if state["summary"] is not None:
            reply += "\nAsk for a new summary to include it."
    return reply
