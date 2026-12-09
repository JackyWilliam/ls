"""Summary tool: answers the research question using ONLY the ranked papers, with in-text citations.

Function: summarize_papers(question, papers, length=150)

Input:
    question (str): the research question.
    papers (list of dict): the ranked papers. Each has at least "title" and "abstract".
    length (int): about how many words the summary should have. 150 if not given.

Output (str): the summary, with generic citations: [1] means papers[0], [2] means papers[1], and so on.
        e.g. "Cameras lose sight of lane markings in snow [1], so some cars add LiDAR [3]."
    The citations tool (citations.py) later turns [1], [2] into APA, MLA or Chicago style.

Raises ValueError if the LLM's answer can't be used.
Test it (from the project folder): python3 -m llm.tools.summary
"""
import re

import ollama

from llm.summarizer import summarize_papers as evidence_grounded_summary
from llm.utils import read_json

# Why sentences with a "paper" number, and not one block of text with [1], [2] typed in it?
# llama3.2 often forgets to type the [1] markers in free text (in a test it forgot them in 2 of 3
# answers), and then the summary can't be used. When every sentence has its own "paper" field, the
# LLM can't leave it out, and Python adds the [1] markers itself. llm/summarizer.py works the same way.

# The prompt has the same parts as every other tool in this project.
instruction = """You write a short literature summary for a researcher. Answer the research question
using ONLY the numbered papers given. Do not use anything you know from elsewhere, and do not invent findings."""

context = """Write the summary as a list of sentences. Each sentence states one finding from one paper,
and gives the number of that paper. Only use the numbers of the papers given. Use several different
papers. Do not put the paper number or the word "paper" inside the sentence text."""

# The example is on purpose about a topic no real question here will be about (city trees). When it was
# about self-driving cars in snow, llama3.2 copied its sentences word for word into real summaries and
# put a real paper's citation on them: made-up findings that look real.
examples = """Research question: How do trees change the temperature of city streets?
Papers:
[1] Street trees and summer heat
We measured air temperature on 60 streets. Streets with many trees were 2.1 degrees cooler at midday.
[2] Tree cover and night-time temperatures
Trees trap some heat under their leaves. At night, streets with many trees cooled more slowly.
Output: {"sentences": [{"text": "Streets with many trees were 2.1 degrees cooler at midday than streets with few trees.", "paper": 1}, {"text": "At night, tree-lined streets cooled more slowly because leaves trap some heat.", "paper": 2}]}"""

output_format = """Return only JSON: {"sentences": [{"text": "one sentence", "paper": 1}, ...]}"""


def sentence_count(length):
    """Turns a length in words into a number of sentences. llama3.2 writes sentences of about 25 words."""
    return max(2, round(length / 25))


def build_prompt(question, papers, length):
    # Each paper is shown to the LLM with its number, so it can say which paper a sentence comes from.
    paper_list = ""
    for number, paper in enumerate(papers, start=1):
        paper_list += f"[{number}] {paper['title']}\n{paper['abstract']}\n"

    return f"""<instruction>{instruction}</instruction>
<context>{context}</context>
<examples>{examples}</examples>
<output_format>{output_format}</output_format>
<query>Research question: {question}
Write {sentence_count(length)} sentences (about {length} words in all).
Papers:
{paper_list}Output:</query>"""


def paper_number(value, paper_count):
    """Turns the LLM's paper number (2, "2" or "[2]") into an int, or None if it is not a real paper."""
    digits = "".join(character for character in str(value) if character.isdigit())
    if digits and 1 <= int(digits) <= paper_count:
        return int(digits)
    return None


def summarize_papers(question, papers, length=150):
    # num_predict caps how much the LLM may write. A word is about 1.5 tokens, and the JSON adds more.
    # llama3.2 often writes more than asked, so there is plenty of extra room: a cut-off answer is broken JSON.
    # Build the summary one sentence at a time, adding the [n] citation after each one.
    # A sentence with no real paper behind it is left out: a made-up citation is worse than none.
    # Take any [n] the LLM typed anyway out of the text, so it is not cited twice.
    # llama3.2 sometimes repeats a sentence word for word. A repeat is left out.
    # llama3.2 often writes far more sentences than it was asked for. Python keeps only as many as
    # the length asks for, so "make it shorter" really makes it shorter.
    # Two cited sentences is the least that counts as a summary.
    # The shared summarizer additionally validates sentence-level evidence before returning the
    # generic [1], [2] citations expected by citations.py.
    return evidence_grounded_summary(question, papers, length)


if __name__ == "__main__":
    sample = [
        {"title": "LiDAR in snow", "abstract": "Snowflakes scatter LiDAR beams. We filter them out and detect 20% more cars."},
        {"title": "Cameras in bad weather", "abstract": "Cameras lose lane markings under snow. We train a model on snowy roads."},
    ]
    print(summarize_papers("How do self-driving cars see the road in snow?", sample, 80))
