"""Ranker: measures how much of the research question a paper covers, so papers can be put in order.

Functions:
    question_parts(research_question)   the two or three things the question combines, each with the
                                        words that papers about it use
    coverage(title, abstract, parts)    how strongly the paper uses the words of each part
    part_weights(all_strengths)         how much each part counts, worked out from all the papers found
    total_score(strengths, weights)     one number for a paper: a higher number is a better match

Sample:
    question_parts("How do self-driving cars see the road when it snows?")
    -> [{"name": "self-driving cars", "words": ["self-driving", "autonomous", "vehicle"]},
        {"name": "seeing the road", "words": ["perception", "lane", "detection", "vision"]},
        {"name": "snow", "words": ["snow", "winter", "ice"]}]
    coverage("Lane detection in snow", "We detect lanes for autonomous cars in snow.", parts) -> [1, 3, 3]

Only question_parts uses the LLM. The scoring is done by counting words, because llama3.2 answered
"yes, the paper is about this part" for nearly every paper when it was asked to judge that itself.
If the LLM's answer can't be used, question_parts returns the question as one part.
Test it: python3 llm/ranker.py
"""
import math
import re

import ollama

if __package__:
    from .utils import read_json
else:
    from utils import read_json

MAX_PARTS = 3
MAX_WORDS = 6

instruction = """You are a librarian. You split one research question into the things it combines, and for each
of them you list the words that research papers about it use."""

context = """A research question combines two or three things: its subject, and one or two things that narrow
the subject down (a condition, a method, a group of people, a goal).

For each part give:
- "name": the part in one to four words, in the words of the question. Put the subject first.
- "words": three to six words that a paper about this part would use in its title or abstract: the main
  word of the part, its other names, and closely related terms.
  - Use single words or two-word phrases, in small letters, in their short form ("battery", not "batteries").
  - Every word or phrase must still mean this part when it stands alone. For a part such as
    "very long documents", keep the describing word in each phrase: "long document", "long text",
    "long sequence". Never "document" or "sequence" alone: those fit short documents too.
  - Do not use words that fit papers on any subject: study, method, system, effect, condition, model,
    analysis, data, performance, approach, learning, network.

Give two parts, or three if the question really has three."""

examples = """Example 1
Question: What makes lithium batteries lose capacity when it is really cold?
Output: {"parts": [{"name": "lithium batteries", "words": ["lithium", "battery", "li-ion", "cell"]}, {"name": "capacity loss", "words": ["capacity", "fade", "degradation", "aging"]}, {"name": "cold", "words": ["cold", "low temperature", "freezing", "winter", "subzero"]}]}

Example 2
Question: Which methods help machine translation for languages with very little training text?
Output: {"parts": [{"name": "machine translation", "words": ["translation", "nmt", "translate"]}, {"name": "very little training text", "words": ["low-resource", "low resource", "scarce", "few-shot", "limited data"]}]}

Example 3
Question: Does free school breakfast improve pupils' test scores?
Output: {"parts": [{"name": "school breakfast", "words": ["breakfast", "school meal", "nutrition"]}, {"name": "pupils' test scores", "words": ["test score", "achievement", "grade", "exam", "academic"]}]}

Example 4 (a part with a describing word: the describing word stays in every phrase)
Question: Can small language models write correct computer programs?
Output: {"parts": [{"name": "small language models", "words": ["small language model", "small llm", "compact llm", "lightweight llm"]}, {"name": "writing computer programs", "words": ["code generation", "program synthesis", "coding", "programming"]}]}"""

output_format = """Return one JSON object and nothing else, with exactly one key, "parts". Each part is an object
with exactly two keys, "name" (a string) and "words" (a list of strings):
{"parts": [{"name": "...", "words": ["...", "..."]}, {"name": "...", "words": ["...", "..."]}]}"""

# The LLM is told not to use these, and sometimes does it anyway. They are in papers of every field,
# so a part would count as covered by almost any paper.
GENERIC = ("model", "method", "system", "study", "effect", "condition", "analysis", "data", "performance",
           "approach", "learning", "network", "algorithm", "framework", "technique", "task", "problem",
           "result", "research", "paper", "nlp", "application", "impact")

# Words that are in the question itself but say nothing about its subject. Used only for the fallback.
COMMON = ("what", "which", "when", "where", "does", "that", "this", "with", "have", "from", "into", "their",
          "really", "very", "best", "good", "like", "know", "about", "there", "these", "those", "using",
          "the", "a", "an", "of", "in", "on", "for", "to", "it", "is", "are", "and", "or", "around", "other")


def build_prompt(research_question):
    prompt = f"""<instruction>{instruction}</instruction>
<context>{context}</context>
<examples>{examples}</examples>
<output_format>{output_format}</output_format>
<query>Question: {research_question}
Output:</query>"""
    return prompt


def read_parts(answer):
    """Returns the usable parts of the LLM's answer as a list of {"name": ..., "words": [...]}."""
    parts = []
    if not isinstance(answer, list):
        return parts
    for part in answer:
        if not isinstance(part, dict) or not isinstance(part.get("name"), str) or not part["name"].strip():
            continue
        words = []
        if isinstance(part.get("words"), list):
            for word in part["words"]:
                if isinstance(word, str):
                    # Only letters, digits, spaces and hyphens are kept, because the words become a search pattern.
                    word = " ".join(re.findall(r"[a-z0-9-]+", word.lower()))
                    if len(word) >= 3 and word not in words and word.rstrip("s") not in GENERIC:
                        words.append(word)
        words = words[:MAX_WORDS]
        # The name of the part is searched for too. The LLM's own list can miss it: for "diffusion
        # models" it gave "ddpm" and "deep diffusion", and a paper titled "... Diffusion Probabilistic
        # Models" then counted as not being about diffusion models.
        name_words = [word for word in re.findall(r"[a-z0-9-]+", part["name"].lower()) if word not in COMMON]
        name = " ".join(name_words)
        # Compared as search patterns, so that "long documents" is not added next to "long document":
        # the same words in the paper would be counted twice.
        if len(name_words) >= 2 and word_pattern(name) not in [word_pattern(word) for word in words]:
            words.append(name)
        if words:
            parts.append({"name": part["name"].strip(), "words": words})
    return parts[:MAX_PARTS]


def question_parts(research_question):
    prompt = build_prompt(research_question)
    tries = 0
    while tries < 3:
        tries += 1
        # The first try uses temperature 0, so the answer changes as little as possible from run to run.
        # It is not fully fixed: two runs on the same question still gave slightly different word lists.
        options = {"num_predict": 400}
        if tries == 1:
            options["temperature"] = 0
        output = ollama.generate(model="llama3.2", prompt=prompt, format="json", options=options)
        parts = read_parts(read_json(output.response).get("parts"))
        if len(parts) >= 2:
            return parts
    # Without an answer from the LLM, the question is one part, and its own longer words are its words.
    words = []
    for word in re.findall(r"[a-z][a-z-]{3,}", research_question.lower()):
        if word not in COMMON and word not in words:
            words.append(word)
    return [{"name": research_question, "words": words}]


def word_pattern(word):
    """Returns a search pattern for one word or phrase of a part."""
    pieces = []
    for piece in re.split(r"[\s-]+", word):
        # The plural "s" is cut off, so "models" also finds "model".
        if len(piece) > 3 and piece.endswith("s"):
            piece = piece[:-1]
        if piece:
            pieces.append(re.escape(piece))
    # Each piece only has to start a word, so "snow" finds "snowy" and "long document" finds
    # "longer documents". Between two pieces there may be a space or a hyphen ("low resource",
    # "low-resource") and up to two other words ("diffusion model" finds "diffusion probabilistic models").
    return r"\b" + r"\w*(?:[\s-]+\w+){0,2}?[\s-]+".join(pieces)


def coverage(title, abstract, parts):
    """Returns one number for each part, 0 to 5: how strongly the paper uses the words of that part."""
    title = title.lower()
    abstract = abstract.lower()
    strengths = []
    for part in parts:
        in_title = False
        count = 0
        for word in part["words"]:
            pattern = word_pattern(word)
            if re.search(pattern, title):
                in_title = True
            count += len(re.findall(pattern, abstract))
        # A word in the title shows that the part is what the paper is about. In the abstract, one use
        # can be a passing remark, so more uses count more, up to three.
        strength = min(count, 3)
        if in_title:
            strength += 2
        strengths.append(strength)
    return strengths


def part_weights(all_strengths):
    """Returns how much each part counts. all_strengths is the answer of coverage for every paper found."""
    if not all_strengths:
        return []
    weights = []
    for position in range(len(all_strengths[0])):
        with_part = len([strengths for strengths in all_strengths if strengths[position] > 0])
        # Nearly every paper that a search finds is about the subject of the question, so that part
        # says little about which paper is the best one. A part that few of the papers have is what
        # makes the question specific, so it counts more.
        weights.append(math.log((len(all_strengths) + 1) / (with_part + 1)) + 0.25)
    return weights


def total_score(strengths, weights):
    score = 0
    for strength, weight in zip(strengths, weights):
        score += strength * weight
    return score


if __name__ == "__main__":
    question = "How do self-driving cars see the road when it snows?"
    parts = question_parts(question)
    print(parts)
    print(coverage("Lane detection in snow", "We detect lanes for autonomous cars on snowy winter roads.", parts))
