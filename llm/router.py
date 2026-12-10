"""Router: reads one chat message and decides which chat tool should handle it.

Function: route(message, history, current_length)

Input:
    message (str): what the researcher just typed in the chat, e.g. "what about rain".
    history (list): the chat so far, as ollama.chat messages: [{"role": "user", "content": "..."}, ...]
                    It helps with short follow-ups such as "make it shorter".
    current_length (int): how many words the summary has now (150 by default).

Output (dict):
    tool (str): one of "rephrase", "follow_up", "summary", "add_doi", "citations", "export",
                or "none" (no tool fits).
    length (int): the summary length the researcher wants (only used by "summary").
    style (str or None): "APA", "MLA" or "Chicago" if the message names one, otherwise None
                         (None means: keep the style the summary has now).
    file_name (str or None): the file name the message gives (only used by "export"), otherwise None.
    directory (str or None): the folder the message gives (only used by "export"), otherwise None.

The router only chooses. It never does the work itself: each tool lives in its own file in llm/tools/.
Test it: python3 llm/router.py
"""
import re

import ollama

if __package__:
    from .utils import read_json
else:
    from utils import read_json

# The names the router may answer with. Anything else counts as "none".
TOOLS = ["rephrase", "follow_up", "summary", "add_doi", "citations", "export", "none"]
STYLES = ["APA", "MLA", "Chicago"]

# The system message tells the LLM its job. It is sent first in every ollama.chat call.
SYSTEM_PROMPT = """You are the router of a literature-review assistant. The researcher has already asked a
research question and has been shown a list of papers. Read the researcher's newest message and choose
the ONE tool that should handle it.

Tools:
- "rephrase": the researcher adds to or changes the research question, e.g. "what about rain",
  "also include drones", "only look at deep learning". The search is done again with the new question.
- "follow_up": the researcher asks to reason about the current results, compare selected papers, explain
  a paper, identify agreements/differences/research gaps, or recommend papers in a related direction,
  e.g. "compare papers 1 and 3", "what do these papers agree on?", "what does paper 2 mean?",
  "recommend related papers about marine pollution". A simple scope change such as "what about rain"
  is rephrase, not follow_up.
- "summary": the researcher wants a summary of the papers, or wants the summary longer or shorter,
  e.g. "summarize the papers", "make it 500 words", "make it shorter", "a bit longer please".
- "add_doi": the researcher gives a DOI or an arXiv ID of a paper to add, e.g. "add 10.48550/arXiv.1706.03762".
- "citations": the researcher wants a different citation style, e.g. "use MLA", "change it to Chicago".
- "export": the researcher wants to save or export the summary to a file, e.g. "save it",
  "export the summary as snow.txt", "save it to C:/Users/me/Documents".
- "none": anything else.

Also give:
- "length": the number of words the summary should have. If the researcher gives a number, use it.
  "shorter" means about half of the current length, "longer" means about double. Otherwise keep the current length.
- "file_name": the file name exactly as the researcher wrote it, or null if they did not write one.
- "directory": the folder exactly as the researcher wrote it, or null if they did not write one.

Return only JSON: {"tool": "...", "length": 150, "file_name": null, "directory": null}"""


def length_from_message(message, current_length):
    """Returns the summary length the message asks for, or None if it does not say."""
    text = message.lower()
    # A number in the message: "make it 500 words" -> 500.
    number = re.search(r"\b(\d{2,4})\b", text)
    if number and 20 <= int(number.group(1)) <= 2000:
        return int(number.group(1))
    # "shorter" -> half of the current length, "longer" -> double.
    if "short" in text or "less" in text:
        return max(20, current_length // 2)
    if "long" in text or "more" in text or "expand" in text:
        return min(2000, current_length * 2)
    return None


def style_from_message(message):
    """Returns the citation style the message names ("APA", "MLA" or "Chicago"), or None if it names none."""
    # Plain Python, not the LLM: a style is always named by one of these three words, so looking for
    # the word is always right. \b means "a whole word", so "mla" is not found inside another word.
    for style in STYLES:
        if re.search(r"\b" + style.lower() + r"\b", message.lower()):
            return style
    return None


def written_in_message(value, message):
    """Returns the value if the researcher really wrote it in the message, otherwise None."""
    # llama3.2 sometimes makes up a file name ("summary.txt") when none was given. Then the tool would
    # not ask the researcher for one. So a name or folder is only used if it is in the message itself.
    if isinstance(value, str) and value.strip() and value.strip().lower() in message.lower():
        return value.strip()
    return None


def file_name_from(value, message):
    """Returns the file name the researcher wrote, or None. A file name has no spaces and has an
    extension, such as "snow.txt"."""
    # Without this check, llama3.2 answered "save it" with the file name "save it".
    name = written_in_message(value, message)
    if name and " " not in name and "/" not in name and "\\" not in name and re.search(r"\.\w+$", name):
        return name
    return None


def directory_from(value, message):
    """Returns the folder the researcher wrote, or None. A folder has a / or \\ in it, or starts with ~."""
    folder = written_in_message(value, message)
    if folder and ("/" in folder or "\\" in folder or folder.startswith("~")):
        return folder
    return None


# Requests that operate on, explain, or extend the current results. Plain Python is the safety net when the
# small model confuses a comparison with a generic summary, or names a tool that does not exist ("explain").
# It deliberately does not match scope changes such as "what about rain", which belong to rephrase.
FOLLOW_UP_PATTERN = (
    r"\b(compare|comparison|contrast|agree|agreement|differ|difference|"
    r"research gap|what does paper|explain paper|recommend\w* (?:related )?papers?|"
    r"find (?:me )?(?:related )?papers?)\b"
)


def route(message, history, current_length=150):
    # The chat so far is sent too, so the LLM knows what "it" means in "make it shorter".
    # Only the last 6 messages are kept: llama3.2 is small and does better with a short context.
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages += history[-6:]
    messages.append({"role": "user",
                     "content": f"Current summary length: {current_length} words.\nNewest message: {message}"})

    is_follow_up = re.search(FOLLOW_UP_PATTERN, message.lower()) is not None

    # Like the other tools in this project, the LLM gets three tries to give a usable answer.
    for _ in range(3):
        response = ollama.chat(model="llama3.2", messages=messages, format="json")
        answer = read_json(response["message"]["content"])

        tool = str(answer.get("tool", "")).strip().lower()
        if tool not in TOOLS:
            if not is_follow_up:
                continue  # not a tool we know: ask again
            # After a comparison llama3.2 kept answering "explain", a tool that does not exist; the message
            # itself already says what it is, so the follow-up rule decides instead of asking again.
            tool = "follow_up"

        # The length must be a sensible whole number. If it is not, the current length is kept.
        try:
            length = int(answer.get("length", current_length))
        except (TypeError, ValueError):
            length = current_length
        if length < 20 or length > 2000:
            length = current_length

        # llama3.2 often gets the length wrong (asked for "500 words", it said 300). Plain Python is
        # more reliable here, so the message itself has the last word when it gives the length.
        length = length_from_message(message, current_length) or length

        style = style_from_message(message)

        # Right after a summary, llama3.2 sends "change it to MLA" to the summary tool (it sees a summary
        # in the chat history), and the summary would be written again in the old style. So: a message
        # that names a style and does not ask for a new length always goes to the citations tool.
        if style and tool in ("summary", "none") and length_from_message(message, current_length) is None:
            tool = "citations"

        if is_follow_up:
            tool = "follow_up"

        return {"tool": tool, "length": length, "style": style,
                "file_name": file_name_from(answer.get("file_name"), message),
                "directory": directory_from(answer.get("directory"), message)}

    # Three bad answers in a row: say no tool fits, and the chat tells the researcher what it can do.
    # A message that is plainly a follow-up still goes to the follow-up tool.
    return {"tool": "follow_up" if is_follow_up else "none", "length": current_length,
            "style": None, "file_name": None, "directory": None}


if __name__ == "__main__":
    print(route(input("Chat message: "), []))
