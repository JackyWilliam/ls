"""Evidence-grounded summarizers for one paper or a selected set of papers.

Functions:
    summarize(paper_text)                         three points about one paper
    summarize_papers(question, papers, length)   synthesis across selected papers
    compare_papers(question, papers, groups)      structured cross-paper analysis

Input:
    paper_text (str): the paper's abstract, one numbered sentence per line ([S1], [S2], ...).

Output (str): three lines, each "- point [S#]", where S# is a sentence of the paper that backs up the point.
    Sample: "- Cameras fail in fog. [S1]\n- The paper tests a LiDAR detector. [S2]\n- It finds 20% more cars. [S3]"

Raises ValueError if the LLM's answer can't be used.
Test it: python3 llm/summarizer.py      Score it: python3 score.py summarizer
"""
import re

import ollama

if __package__:
    from .utils import read_json
else:
    from utils import read_json

instruction = """You are a careful scientific-paper summarizer. Read the numbered abstract and
return exactly three concise, factual summary points. Every point must be supported by the one
sentence number supplied with it. Do not add facts that are not in the abstract."""

context = """Each input sentence begins with a label such as [S1]. Summarize the paper's main
purpose, approach or evidence, and most important finding when those details are available. A point
may paraphrase its cited sentence, but it must not make a stronger claim than that sentence. Use only
sentence labels that occur in the input. Keep each point to one sentence, omit citation labels from
the point text, and return exactly three point objects."""

examples = """Example input:
[S1] Urban trees can reduce summer heat, but their effects vary by street design.
[S2] We measured air temperature on 60 streets with different amounts of tree cover.
[S3] Streets with high tree cover were 2.1 degrees Celsius cooler at midday.

Example output:
{"points": [{"text": "Urban trees can reduce summer heat, with effects that vary by street design.", "sentence": "S1"}, {"text": "The study measured air temperature on 60 streets with different levels of tree cover.", "sentence": "S2"}, {"text": "Highly tree-covered streets were 2.1 degrees Celsius cooler at midday.", "sentence": "S3"}]}"""

output_format = """Return only valid JSON with exactly this shape:
{"points": [{"text": "first summary point", "sentence": "S1"}, {"text": "second summary point", "sentence": "S2"}, {"text": "third summary point", "sentence": "S3"}]}
The points list must contain exactly three objects. Each object must contain a non-empty string under
"text" and a sentence label in the exact form "S" followed by digits under "sentence". Do not put
Markdown, [S#] tags, or line breaks inside "text"."""


def build_prompt(paper_text):
    prompt = f"""<instruction>{instruction}</instruction>
<context>{context}</context>
<examples>{examples}</examples>
<output_format>{output_format}</output_format>
<query>Paper:
{paper_text}
Output:</query>"""
    return prompt


def summarize(paper_text):
    prompt = build_prompt(paper_text)

    for _ in range(3):
        output = ollama.generate(
            model="llama3.2",
            prompt=prompt,
            format="json",
            options={"num_predict": 500},
        )
        answer = read_json(output.response)
        points = answer.get("points") if isinstance(answer, dict) else None

        if not isinstance(points, list) or len(points) != 3:
            continue

        lines = []
        usable = True
        for point in points:
            if not isinstance(point, dict):
                usable = False
                break

            text = point.get("text")
            sentence = point.get("sentence")
            if not isinstance(text, str) or not text.strip():
                usable = False
                break
            if not isinstance(sentence, str) or not sentence.startswith("S") or not sentence[1:].isdigit():
                usable = False
                break
            if f"[{sentence}]" not in paper_text:
                usable = False
                break

            # Whitespace is normalized so every point always occupies exactly one output line.
            clean_text = " ".join(text.split())
            if f"[{sentence}]" in clean_text:
                clean_text = clean_text.replace(f"[{sentence}]", "").strip()
            if not clean_text:
                usable = False
                break
            lines.append(f"- {clean_text} [{sentence}]")

        if usable:
            return "\n".join(lines)

    raise ValueError("The model did not return three usable summary points")


# Multi-paper output keeps both levels of evidence. P2:S3 means sentence S3 of the second
# selected paper. This avoids confusing two different abstracts that both contain an [S1].
MULTI_SECTIONS = ("shared_findings", "differences", "methods", "research_gaps")

multi_instruction = """You are a careful literature-review assistant. Use only the selected paper
abstracts supplied by the researcher. Synthesize their evidence without adding outside facts. Every
claim must name the paper and abstract sentence that supports it."""

multi_context = """A paper is labelled P1, P2, and so on. Sentences inside each abstract are labelled
S1, S2, and so on. Evidence must use those exact labels. A synthesis claim may use one or several
papers. A comparison claim must use at least two different papers. State limitations as limitations
of the selected abstracts, not as universal claims about the entire research field."""


def _numbered_abstract(paper):
    """Return a numbered abstract without requiring callers to know the arXiv helper."""
    numbered = paper.get("numbered_abstract")
    if isinstance(numbered, str) and numbered.strip():
        return numbered.strip()
    abstract = paper.get("abstract")
    if not isinstance(abstract, str) or not abstract.strip():
        return ""
    sentences = re.split(r"(?<=[.!?])\s+", " ".join(abstract.split()))
    return "\n".join(f"[S{i}] {sentence}" for i, sentence in enumerate(sentences, start=1))


def _paper_context(papers, groups=None):
    blocks = []
    for number, paper in enumerate(papers, start=1):
        title = " ".join(str(paper.get("title", f"Paper {number}")).split())
        abstract = _numbered_abstract(paper)
        if not abstract:
            raise ValueError(f"Paper {number} has no usable abstract")
        blocks.append(f"[P{number}] {title}\n{abstract}")

    group_text = ""
    if isinstance(groups, dict) and groups:
        lines = []
        for name, members in groups.items():
            if not isinstance(name, str) or not isinstance(members, list):
                continue
            labels = []
            for member in members:
                try:
                    number = int(member)
                except (TypeError, ValueError):
                    continue
                if 1 <= number <= len(papers) and f"P{number}" not in labels:
                    labels.append(f"P{number}")
            if labels:
                lines.append(f"{name}: {', '.join(labels)}")
        if lines:
            group_text = "\nResearcher-defined groups:\n" + "\n".join(lines)
    return "\n\n".join(blocks) + group_text


def _claim_count(length):
    # About 30 words a claim: the prompt asks for this many, and _fit_to_length keeps no more.
    return max(2, round(length / 30))


def build_synthesis_prompt(question, papers, length=150):
    count = _claim_count(length)
    output_format = """Return only valid JSON with this shape:
{"claims": [{"text": "one synthesis claim", "evidence": [{"paper": 1, "sentences": ["S1"]}]}]}
Every claim needs at least one evidence object. Do not put citation tags in the claim text."""
    return f"""<instruction>{multi_instruction}</instruction>
<context>{multi_context}</context>
<output_format>{output_format}</output_format>
<query>Research question: {question}
Write {count} concise claims (about {length} words in total) that synthesize several selected papers.
Selected papers:
{_paper_context(papers)}
Output:</query>"""


def build_comparison_prompt(question, papers, groups=None, length=400):
    output_format = """Return only valid JSON with exactly these four list keys:
{"shared_findings": [{"text": "...", "evidence": [{"paper": 1, "sentences": ["S1"]}, {"paper": 2, "sentences": ["S2"]}]}],
 "differences": [{"text": "...", "evidence": [{"paper": 1, "sentences": ["S2"]}, {"paper": 2, "sentences": ["S3"]}]}],
 "methods": [{"text": "...", "evidence": [{"paper": 1, "sentences": ["S2"]}, {"paper": 2, "sentences": ["S2"]}]}],
 "research_gaps": [{"text": "...", "evidence": [{"paper": 1, "sentences": ["S1"]}, {"paper": 2, "sentences": ["S1"]}]}]}
Write one to three claims in every section. Every claim must cite at least two different papers. Do not
put citation tags in claim text. A research gap means a connection or question not addressed by the
selected abstracts; do not claim that no paper anywhere has studied it."""
    return f"""<instruction>{multi_instruction}</instruction>
<context>{multi_context}</context>
<output_format>{output_format}</output_format>
<query>Research question: {question}
Write a cross-paper analysis of about {length} words.
Selected papers:
{_paper_context(papers, groups)}
Output:</query>"""


def _sentence_label(value):
    label = str(value).strip().strip("[]").upper()
    return label if re.fullmatch(r"S\d+", label) else None


def _drop_paper_labels(text, paper_count):
    """Takes the labels P1, P2 ... out of a claim that will be cited with [1], [2], where they point at nothing
    the reader can see. Lead-ins such as ", as shown by P1 and P2" are removed; a label inside the sentence
    becomes a plain phrase ("one study", "two studies"), so the claim and its citation are kept."""
    # Longest numbers first, so P12 is not read as P1. "\b" keeps a term such as "P300" from matching.
    label = r"P(?:%s)\b" % "|".join(str(number) for number in range(paper_count, 0, -1))
    labels = rf"(?:papers?\s+)?{label}(?:\s*(?:,|and|&)\s*{label})*"
    text = re.sub(rf"\s*,?\s*\b(?:as\s+)?(?:demonstrated|shown|reported|noted|found|described|seen|"
                  rf"discussed|mentioned|suggested|highlighted)\s+(?:by|in)\s+{labels}", "", text, flags=re.I)
    text = re.sub(rf"^\s*(?:in|according to|from)\s+{labels}\s*,\s*", "", text, flags=re.I)
    text = re.sub(rf"\s*\(\s*{labels}\s*\)", "", text)

    def phrase(match):
        count = len(re.findall(label, match.group(0)))
        if match.group(1):                       # "both P1 and P2", "all P1, P2 and P3"
            return f"{match.group(1)} studies"
        return {1: "one study", 2: "two studies", 3: "three studies"}.get(count, "several studies")

    text = re.sub(rf"\b(?:(both|all)\s+)?{labels}", phrase, text, flags=re.I)
    text = re.sub(r"\s+([.,;:])", r"\1", text)
    text = re.sub(r"^[\s,;:]+", "", text).strip()
    if not text:
        return None
    return text[0].upper() + text[1:]


def _render_claim(claim, papers, minimum_papers=1, detailed_citations=True):
    if not isinstance(claim, dict) or not isinstance(claim.get("text"), str):
        return None
    text = " ".join(claim["text"].split())
    # Python owns citation formatting; model-written tags are removed to prevent false citations.
    text = re.sub(r"\s*\[P?\d+(?::S\d+)?(?:\s*;\s*P?\d+(?::S\d+)?)*\]", "", text).strip()
    # Tags in parentheses, such as "(P1 S1)" or "(P2:S1, P2:S2)", are removed too. Only a group made of nothing
    # but labels matches, so "(2021)" or "(3D)" stay.
    text = re.sub(r"\s*\(\s*(?:P\d{1,2}|S\d{1,2})(?:\s*[:;,]?\s*(?:P\d{1,2}|S\d{1,2}))*\s*\)", "", text).strip()
    if not detailed_citations:
        # The [1], [2] citations give no P labels to the reader, so a label in the text points at nothing.
        # The comparison keeps them: it lists P1, P2 ... with their papers.
        text = _drop_paper_labels(text, len(papers))
        if text is None:
            return None
    evidence = claim.get("evidence")
    if not text or not isinstance(evidence, list):
        return None

    citations = []
    paper_numbers = set()
    for item in evidence:
        if not isinstance(item, dict):
            return None
        try:
            paper_number = int(item.get("paper"))
        except (TypeError, ValueError):
            return None
        if not 1 <= paper_number <= len(papers):
            return None
        sentences = item.get("sentences")
        if not isinstance(sentences, list) or not sentences:
            return None
        numbered = _numbered_abstract(papers[paper_number - 1])
        labels = []
        for value in sentences:
            label = _sentence_label(value)
            if label is None or f"[{label}]" not in numbered:
                return None
            if label not in labels:
                labels.append(label)
        paper_numbers.add(paper_number)
        citation = f"P{paper_number}:" + ",".join(labels)
        if citation not in citations:
            citations.append(citation)

    if len(paper_numbers) < minimum_papers:
        return None
    if not detailed_citations:
        generic = " ".join(f"[{number}]" for number in sorted(paper_numbers))
        return f"{text} {generic}"
    return f"{text} [{'; '.join(citations)}]"


def _generate_json(prompt, length):
    # The summary and the comparison are answers the user reads in the chat, and the course requires
    # ollama.chat() wherever the user talks to the LLM. One user message is the same input generate() gave.
    output = ollama.chat(
        model="llama3.2",
        messages=[{"role": "user", "content": prompt}],
        format="json",
        options={"num_predict": max(1000, length * 4 + 500)},
    )
    return read_json(output["message"]["content"])


def summarize_papers(question, papers, length=150):
    """Synthesize two or more selected papers and retain paper/sentence-level citations."""
    if not isinstance(papers, list) or len(papers) < 2:
        raise ValueError("A multi-paper summary needs at least two papers")
    prompt = build_synthesis_prompt(question, papers, length)
    for _ in range(3):
        try:
            answer = _generate_json(prompt, length)
        except ollama.ResponseError:
            # Ollama aborts a looping answer ("token repeat limit reached", HTTP 500): one failed try, not a crash.
            continue
        claims = answer.get("claims")
        if not isinstance(claims, list):
            continue
        rendered = []
        for claim in claims:
            line = _render_claim(claim, papers, detailed_citations=False)
            if line and line not in rendered:
                rendered.append(line)
        rendered = _fit_to_length(rendered, length)
        cited_papers = {number for line in rendered for number in re.findall(r"\[(\d+)\]", line)}
        if len(rendered) >= 2 and len(cited_papers) >= 2:
            return "\n".join(f"- {line}" for line in rendered)
    raise ValueError("The model did not return a usable multi-paper synthesis")


def _cited(line):
    return set(re.findall(r"\[(\d+)\]", line))


def _fit_to_length(lines, length):
    """Keeps only as many claims as the prompt asked for, so "120 words" or "make it shorter" is what the
    reader gets: llama3.2 often writes far more claims than asked. If the claims kept all cite one paper,
    the last one gives way to the first claim from another paper, since a synthesis needs two papers."""
    limit = _claim_count(length)
    kept = lines[:limit]
    cited = set().union(*map(_cited, kept)) if kept else set()
    if len(cited) < 2:
        other = next((line for line in lines[limit:] if _cited(line) - cited), None)
        if other:
            kept = kept[:-1] + [other]
    return kept


def compare_papers(question, papers, groups=None, length=400):
    """Compare selected papers in four evidence-grounded sections."""
    if not isinstance(papers, list) or len(papers) < 2:
        raise ValueError("A cross-paper analysis needs at least two papers")
    prompt = build_comparison_prompt(question, papers, groups, length)
    headings = {
        "shared_findings": "Shared findings",
        "differences": "Key differences",
        "methods": "Methods and evidence",
        "research_gaps": "Research gaps",
    }
    for _ in range(3):
        try:
            answer = _generate_json(prompt, length)
        except ollama.ResponseError:
            # Ollama aborts a looping answer ("token repeat limit reached", HTTP 500): one failed try, not a crash.
            continue
        sections = []
        usable = True
        for key in MULTI_SECTIONS:
            claims = answer.get(key)
            if not isinstance(claims, list):
                usable = False
                break
            rendered = []
            for claim in claims:
                line = _render_claim(claim, papers, minimum_papers=2)
                if line and line not in rendered:
                    rendered.append(line)
            if not rendered:
                usable = False
                break
            sections.append(f"{headings[key]}:\n" + "\n".join(f"- {line}" for line in rendered))
        if usable:
            return "\n\n".join(sections)
    raise ValueError("The model did not return a usable cross-paper analysis")


if __name__ == "__main__":
    paper = "[S1] Cameras fail in fog.\n[S2] We test a LiDAR detector on 300 foggy scenes.\n[S3] It finds 20% more cars."
    print(summarize(paper))
