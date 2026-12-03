"""LS.2 Detail: pulls out the task, data, method and results of a paper, each with an exact quote.

Function: extract(paper_text)

Input:
    paper_text (str): the paper's abstract, one numbered sentence per line ([S1], [S2], ...).

Output (dict): four keys, task, data, method and results. Each value is a dict with:
    value (str): a short phrase in your own words.
    quote (str): the sentence of the paper that shows it, copied word for word (without the [S1] tag).
    Sample: {"task": {"value": "3D object detection in fog", "quote": "We detect cars in fog."}, ...}

Every quote must be found in the paper text, word for word.
Raises ValueError if the LLM's answer can't be used.
Test it: python3 llm/details.py      Score it: python3 score.py details
"""
import difflib
import re

import ollama

if __package__:
    from .utils import read_json
else:
    from utils import read_json

KEYS = ["task", "data", "method", "results"]

instruction = """You are a careful research assistant. You read the abstract of one research paper and pull out
four details: its task, its data, its method and its results. For each detail you give a short phrase in your
own words and one sentence of the paper, copied word for word, that shows it."""

context = """The paper is given as numbered sentences, one per line: [S1], [S2], ...

The four details:
- task: the problem the paper works on, or its goal.
- data: what the work is based on or tested on: a dataset, recordings, measurements, experiments or
  simulations. For a review paper, what it reviews.
- method: what the authors do or build: the approach, model, system, dataset or analysis.
- results: what they found, showed, achieved or concluded.

Rules for "value": a short phrase of at most 15 words, in your own words. Use only facts from the paper.

Rules for "quote":
- Copy exactly ONE whole sentence of the paper, character by character: the same words, numbers, symbols
  and punctuation, even if the sentence has a mistake.
- Leave out the [S#] tag at the start of the sentence.
- Do not shorten, join, correct or reword the sentence.
- Every detail needs a quote. If the paper does not state a detail directly, use the sentence that comes
  closest. The same sentence may be used for more than one detail."""

# The example papers are made up. No test paper is copied here, so the tests stay fair.
examples = """Example 1
Paper:
[S1] Cameras often miss pedestrians in heavy fog.
[S2] We propose MistNet, a detector that fuses camera images with radar points.
[S3] We train and test it on 12,000 foggy frames recorded on a test track.
[S4] MistNet raises pedestrian recall from 61% to 78%.
Output:
{"task": {"value": "detecting pedestrians in heavy fog", "quote": "Cameras often miss pedestrians in heavy fog."}, "data": {"value": "12,000 foggy frames from a test track", "quote": "We train and test it on 12,000 foggy frames recorded on a test track."}, "method": {"value": "MistNet, a camera and radar fusion detector", "quote": "We propose MistNet, a detector that fuses camera images with radar points."}, "results": {"value": "pedestrian recall rises from 61% to 78%", "quote": "MistNet raises pedestrian recall from 61% to 78%."}}

Example 2 (a short paper: one sentence is used for two details)
Paper:
[S1] Snow on the road hides lane markings from cameras.
[S2] This paper presents WinterLane, a set of 5,000 labelled images of snowy roads from three cities.
[S3] Two common lane detectors lose about half of their accuracy on it.
Output:
{"task": {"value": "finding lane markings on snowy roads", "quote": "Snow on the road hides lane markings from cameras."}, "data": {"value": "5,000 labelled images of snowy roads", "quote": "This paper presents WinterLane, a set of 5,000 labelled images of snowy roads from three cities."}, "method": {"value": "building the WinterLane image set", "quote": "This paper presents WinterLane, a set of 5,000 labelled images of snowy roads from three cities."}, "results": {"value": "two lane detectors lose about half their accuracy", "quote": "Two common lane detectors lose about half of their accuracy on it."}}"""

output_format = """Return one JSON object and nothing else. It has exactly these four keys: "task", "data",
"method", "results". Each value is an object with exactly two keys, "value" and "quote", and both are strings:
{"task": {"value": "...", "quote": "..."}, "data": {"value": "...", "quote": "..."}, "method": {"value": "...", "quote": "..."}, "results": {"value": "...", "quote": "..."}}
No lists, no extra keys, no text before or after the JSON. If a sentence has a double quote mark in it,
write it as \\" inside the JSON string."""


def build_prompt(paper_text):
    prompt = f"""<instruction>{instruction}</instruction>
<context>{context}</context>
<examples>{examples}</examples>
<output_format>{output_format}</output_format>
<query>Paper:
{paper_text}
Output:</query>"""
    return prompt


def paper_sentences(paper_text):
    """Returns the sentences of the paper as a list, without their [S#] tags."""
    sentences = []
    for piece in re.split(r"\s*\[S\d+\]\s*", paper_text):
        if piece:
            sentences.append(piece)
    return sentences


def match_sentence(quote, sentences):
    """Returns the sentence of the paper that the LLM's quote was copied from, or "" if there is none.

    A small LLM rarely copies a long sentence perfectly: it keeps the [S#] tag, cuts the sentence short,
    or changes a comma or a misspelled word. The quote still shows which sentence it meant, so this
    returns that sentence exactly as it is in the paper. The quote in the output is then always word for word.
    """
    quote = re.sub(r"^\[?S\d+\]?[:.]?\s*", "", quote.strip()).strip()
    # One or two words could be part of almost any sentence, so they do not show which one was meant.
    if len(quote.split()) < 3:
        return ""
    # Compare in small letters: when the LLM starts its quote in the middle of a sentence
    # ("..., and we observe ..."), it gives the first word a capital letter ("We observe ...").
    quote_low = quote.lower()
    for sentence in sentences:
        sentence_low = sentence.lower()
        # Either the quote is a part of this sentence, or it runs on past the end of it.
        if quote_low in sentence_low or sentence_low in quote_low:
            return sentence
    # No exact match: take the most similar sentence, but only if it is nearly the same text.
    # 0.8 allows a few changed characters and still rejects a quote the LLM wrote in its own words.
    close = difflib.get_close_matches(quote, sentences, n=1, cutoff=0.8)
    if close:
        return close[0]
    return ""


def check_answer(answer, sentences):
    """Returns the four details with quotes that are in the paper, or None if the answer can't be used."""
    details = {}
    for key in KEYS:
        detail = answer.get(key)
        if not isinstance(detail, dict):
            return None
        value = detail.get("value")
        quote = detail.get("quote")
        if not isinstance(value, str) or not value.strip() or not isinstance(quote, str):
            return None
        sentence = match_sentence(quote, sentences)
        if not sentence:
            return None
        details[key] = {"value": value.strip(), "quote": sentence}
    return details


def extract(paper_text):
    prompt = build_prompt(paper_text)
    sentences = paper_sentences(paper_text)
    tries = 0
    # The LLM does not give the same answer every time, so the same prompt can work on the next try.
    while tries < 3:
        tries += 1
        output = ollama.generate(model="llama3.2", prompt=prompt, format="json", options={"num_predict": 500})
        answer = read_json(output.response)
        details = check_answer(answer, sentences)
        if details is not None:
            return details
    raise ValueError("extract: the LLM gave no usable answer in 3 tries")


if __name__ == "__main__":
    paper = "[S1] Cameras fail in fog.\n[S2] We test a LiDAR detector on 300 foggy scenes.\n[S3] It finds 20% more cars."
    print(extract(paper))
