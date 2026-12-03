"""LS.3 Summarizer: writes a three-point summary of a paper. Each point names the sentence it comes from.

Function: summarize(paper_text)

Input:
    paper_text (str): the paper's abstract, one numbered sentence per line ([S1], [S2], ...).

Output (str): three lines, each "- point [S#]", where S# is a sentence of the paper that backs up the point.
    Sample: "- Cameras fail in fog. [S1]\n- The paper tests a LiDAR detector. [S2]\n- It finds 20% more cars. [S3]"

Raises ValueError if the LLM's answer can't be used.
Test it: python3 llm/summarizer.py      Score it: python3 score.py summarizer
"""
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


if __name__ == "__main__":
    paper = "[S1] Cameras fail in fog.\n[S2] We test a LiDAR detector on 300 foggy scenes.\n[S3] It finds 20% more cars."
    print(summarize(paper))
