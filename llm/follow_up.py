"""Understand a follow-up question without mixing dialogue logic into question cleaning.

Function: classify_follow_up(original_question, follow_up, current_papers=None)

The result tells the caller whether to clarify, extend, recommend, or compare, and supplies one
standalone research question that the existing search pipeline can use.
"""

import re

import ollama

if __package__:
    from .utils import read_json
else:
    from utils import read_json


INTENTS = {"clarify", "extend", "recommend", "compare"}

chat_instruction = """Classify a researcher's follow-up about papers already found. Do not answer it."""

chat_context = """Choose one intent:
- clarify: explain a paper or answer a question about current results
- extend: continue into a related topic or domain
- recommend: find or recommend additional related papers
- compare: compare papers, agreements, differences, methods, or research gaps"""

instruction = """You help a researcher continue a literature-search conversation. Interpret the
follow-up using the original research question, but do not answer it and do not invent paper titles."""

context = """Choose exactly one intent:
- clarify: asks for more explanation about the same topic or papers
- extend: carries the topic to a new condition, population, domain, or environmental medium
- recommend: explicitly asks to find or recommend related papers
- compare: asks to compare, contrast, combine, or cross-analyze papers or fields
Write a standalone new_question that preserves the relevant original topic and includes the follow-up.
Reuse the researcher's topic words wherever possible. Do not introduce a third field, domain, population,
method, or environmental medium that the researcher did not mention. source_topic and target_topic must
be short descriptions. relationship explains how the two user-mentioned topics connect."""

output_format = """Return only valid JSON:
{"intent": "clarify|extend|recommend|compare", "new_question": "... ?", "source_topic": "...",
 "target_topic": "...", "relationship": "..."}"""

# These words may be needed to turn a request into a standalone question. Other content words should
# already occur in the original question or follow-up; otherwise the model may have invented a topic.
BRIDGE_WORDS = {
    "compare", "comparison", "selected", "papers", "paper", "studies", "study", "research",
    "translate", "related", "relation", "together", "both", "including",
    "environment", "environments", "ecosystem", "ecosystems",
}

WORD_CONCEPTS = {
    "air": "atmosphere", "atmospheric": "atmosphere", "atmosphere": "atmosphere",
    "sea": "marine", "ocean": "marine", "oceans": "marine", "marine": "marine",
    "affect": "effect", "affects": "effect", "effect": "effect", "effects": "effect",
    "impact": "effect", "impacts": "effect",
    "environment": "environment", "environments": "environment",
    "ecosystem": "environment", "ecosystems": "environment",
}

STOPWORDS = {"the", "and", "for", "with", "from", "that", "this", "what", "how", "does", "its", "about"}


def _content_words(text):
    # Three-letter domain terms such as "air" and "sea" are meaningful here.
    return set(re.findall(r"[a-z]{3,}", text.lower())) - STOPWORDS


def _concept(word):
    return WORD_CONCEPTS.get(word, word.rstrip("s"))


def _unexpected_topic_words(question, original_question, follow_up):
    allowed = {_concept(word) for word in _content_words(original_question + " " + follow_up) | BRIDGE_WORDS}
    unexpected = set()
    for word in _content_words(question):
        if _concept(word) in allowed:
            continue
        unexpected.add(word)
    return unexpected


def build_prompt(original_question, follow_up, current_papers=None):
    titles = []
    if isinstance(current_papers, list):
        for paper in current_papers[:8]:
            if isinstance(paper, dict) and isinstance(paper.get("title"), str):
                titles.append(paper["title"])
    paper_context = "\nCurrent paper titles: " + " | ".join(titles) if titles else ""
    return f"""<instruction>{instruction}</instruction>
<context>{context}</context>
<output_format>{output_format}</output_format>
<query>Original research question: {original_question}
Follow-up: {follow_up}{paper_context}
Output:</query>"""


def classify_follow_up(original_question, follow_up, current_papers=None):
    if not isinstance(original_question, str) or not original_question.strip():
        raise ValueError("The original research question is required")
    if not isinstance(follow_up, str) or not follow_up.strip():
        raise ValueError("The follow-up question is required")
    prompt = build_prompt(original_question, follow_up, current_papers)
    for _ in range(3):
        output = ollama.generate(
            model="llama3.2", prompt=prompt, format="json", options={"num_predict": 350, "temperature": 0}
        )
        answer = read_json(output.response)
        intent = answer.get("intent")
        new_question = answer.get("new_question")
        fields = (answer.get("source_topic"), answer.get("target_topic"), answer.get("relationship"))
        if intent not in INTENTS or not isinstance(new_question, str) or len(new_question.split()) < 3:
            continue
        if not all(isinstance(value, str) and value.strip() for value in fields):
            continue
        # Any remaining new content word indicates that llama3.2 may have added a topic (for example
        # "terrestrial") that the user never asked for. Common domain synonyms are normalized above.
        if _unexpected_topic_words(new_question, original_question, follow_up):
            continue
        return {
            "intent": intent,
            "new_question": " ".join(new_question.split()),
            "source_topic": " ".join(fields[0].split()),
            "target_topic": " ".join(fields[1].split()),
            "relationship": " ".join(fields[2].split()),
        }
    raise ValueError("The model did not return a usable follow-up interpretation")


def classify_chat_follow_up(original_question, follow_up, current_papers=None):
    """Classify a chat follow-up without requiring the model to rewrite the research question."""
    if not isinstance(original_question, str) or not original_question.strip():
        raise ValueError("The original research question is required")
    if not isinstance(follow_up, str) or not follow_up.strip():
        raise ValueError("The follow-up question is required")
    titles = []
    if isinstance(current_papers, list):
        titles = [paper.get("title", "") for paper in current_papers[:8] if isinstance(paper, dict)]
    prompt = f"""<instruction>{chat_instruction}</instruction>
<context>{chat_context}</context>
<output_format>Return only JSON: {{"intent": "clarify|extend|recommend|compare"}}</output_format>
<query>Research question: {original_question}
Current paper titles: {' | '.join(title for title in titles if title)}
Follow-up: {follow_up}
Output:</query>"""
    for attempt in range(3):
        options = {"num_predict": 80, "temperature": 0 if attempt == 0 else 0.2}
        output = ollama.generate(model="llama3.2", prompt=prompt, format="json", options=options)
        intent = read_json(output.response).get("intent")
        if intent in INTENTS:
            return intent
    raise ValueError("The model did not identify the follow-up intent")


def clarify_papers(question, follow_up, papers):
    """Answer one follow-up using only selected abstracts, with paper/sentence evidence."""
    if not isinstance(papers, list) or not papers:
        raise ValueError("A clarification needs at least one paper")
    # Import here to keep this module's intent classifier lightweight and avoid duplicating the
    # summarizer's paper/sentence validation rules.
    from .summarizer import _paper_context, _render_claim

    prompt = f"""<instruction>Answer the follow-up using ONLY the selected paper abstracts. Do not use
outside knowledge. Give a concise answer and cite every supporting paper and abstract sentence.</instruction>
<output_format>Return only JSON:
{{"text": "answer", "evidence": [{{"paper": 1, "sentences": ["S1"]}}]}}
The sentences list must contain ONLY labels such as "S1" or "S2", never sentence text.</output_format>
<context>Keep details from different papers separate. If the follow-up names one paper, answer only
from that paper. Do not combine a method or finding from another paper.</context>
<query>Research question: {question}
Follow-up: {follow_up}
Selected papers:
{_paper_context(papers)}
Output:</query>"""
    for _ in range(3):
        # This is the answer the user reads, so it uses ollama.chat() as the course requires; the intent
        # classifiers above are routing, which the course allows on ollama.generate().
        output = ollama.chat(
            model="llama3.2", messages=[{"role": "user", "content": prompt}], format="json",
            options={"num_predict": 500},
        )
        answer = read_json(output["message"]["content"])
        # llama3.2 sometimes quotes the supporting sentence even when asked for its S-label. Convert
        # an exact abstract sentence back to its label before applying the normal evidence validator.
        for item in answer.get("evidence", []) if isinstance(answer.get("evidence"), list) else []:
            if not isinstance(item, dict) or not isinstance(item.get("sentences"), list):
                continue
            try:
                paper_number = int(item.get("paper"))
            except (TypeError, ValueError):
                continue
            if not 1 <= paper_number <= len(papers):
                continue
            numbered = _paper_context([papers[paper_number - 1]])
            labelled = {
                " ".join(text.split()).lower().rstrip("."): label
                for label, text in re.findall(r"\[(S\d+)\]\s*([^\n]+)", numbered)
            }
            normalized = []
            for value in item["sentences"]:
                clean = " ".join(str(value).split()).lower().rstrip(".")
                normalized.append(labelled.get(clean, value))
            item["sentences"] = normalized
        rendered = _render_claim(answer, papers, detailed_citations=True)
        if rendered:
            return rendered
    raise ValueError("The model did not return an evidence-grounded clarification")
