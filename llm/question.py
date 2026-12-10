"""Question cleaner: turns a spoken research question into a clean written one.

Function: clean_question(spoken_question)

Input:
    spoken_question (str): the question as the researcher said it, with filler words from speech to text.
    Sample: "umm so like, how do self-driving cars, you know, see the road when it snows?"

Output (str): the same question without the filler words.
    Sample: "How do self-driving cars see the road when it snows?"

If the LLM's answer can't be used, the filler words are cut out with a word list instead, so this
function always returns a question.
Test it: python3 llm/question.py
"""
import re

import ollama

if __package__:
    from .utils import read_json
else:
    from utils import read_json

# Used only when the LLM gives no usable answer.
FILLERS = r"\b(?:umm+|uhh*|um|er|erm|hmm+|you know|i mean|sort of|kind of|basically|actually|well)\b,?"

instruction = """You are an editor. A researcher asked a research question out loud, and speech to text wrote
it down. You rewrite it as one clean written question."""

context = """Rules:
- Take out filler words: umm, uh, like (when it is filler), you know, so, I mean, well, basically, kind of.
- Take out a lead-in that is not part of the question: "so I was wondering", "I guess what I want to know is".
- Keep every word that says what the question is about. Do not add a topic, a method or a detail.
- Do not answer the question. Write one question that ends with a question mark."""

examples = """Example 1
Spoken: umm so like, what makes lithium batteries, you know, lose capacity when it is really cold?
Output: {"question": "What makes lithium batteries lose capacity when it is really cold?"}

Example 2
Spoken: so I was wondering, uh, which methods kind of help machine translation for, like, languages with very little training text
Output: {"question": "Which methods help machine translation for languages with very little training text?"}

Example 3 (already clean: return it as it is)
Spoken: Does free school breakfast improve pupils' test scores?
Output: {"question": "Does free school breakfast improve pupils' test scores?"}"""

output_format = """Return one JSON object and nothing else, with exactly one key:
{"question": "..."}"""


def build_prompt(spoken_question):
    prompt = f"""<instruction>{instruction}</instruction>
<context>{context}</context>
<examples>{examples}</examples>
<output_format>{output_format}</output_format>
<query>Spoken: {spoken_question}
Output:</query>"""
    return prompt


def content_words(text):
    """Returns the words of the text that have four or more letters, in small letters."""
    return set(re.findall(r"[a-z]{4,}", text.lower()))


def clean_question(spoken_question):
    prompt = build_prompt(spoken_question)
    spoken_words = content_words(spoken_question)
    tries = 0
    while tries < 3:
        tries += 1
        # The first try uses temperature 0, so the same question is cleaned the same way every run.
        options = {"num_predict": 200}
        if tries == 1:
            options["temperature"] = 0
        # These are the user's own words, and the course requires ollama.chat() wherever the user talks
        # to the LLM. One user message gives llama3.2 the same input that ollama.generate() did.
        output = ollama.chat(model="llama3.2", messages=[{"role": "user", "content": prompt}], format="json",
                             options=options)
        question = read_json(output["message"]["content"]).get("question")
        if not isinstance(question, str) or not question.strip():
            continue
        question = " ".join(question.split())
        # The whole search is built on this question. If the LLM brings in words that the researcher
        # did not say, it has changed the question (or started to answer it), so that answer is not used.
        new_words = content_words(question) - spoken_words
        if len(new_words) <= 1 and len(question.split()) >= 3:
            return question
    question = " ".join(re.sub(FILLERS, " ", spoken_question, flags=re.IGNORECASE).split())
    return question or spoken_question


if __name__ == "__main__":
    print(clean_question(input("Spoken question: ")))
