"""LS.1 Screener: decides if a paper fits the research question.

Function: screen(paper_text, research_question, criteria="")

Input:
    paper_text (str): the paper's abstract (plain text or numbered sentences [S1], [S2], ...).
    research_question (str): the question the review is about.
    criteria (str, optional): which studies to include and which to exclude.

Output (dict):
    decision (str): include or exclude.
    reason (str): one short sentence grounded in the abstract explaining why.

Raises ValueError if the LLM's answer can't be used.
Test it: python3 llm/screener.py      Score it: python3 score.py screener
"""
import ollama

# This lets the file work both as "python3 llm/screener.py" and as "from llm.screener import ...".
if __package__:
    from .utils import read_json
else:
    from utils import read_json

DECISIONS = ["include", "exclude"]

# --- Strict mode (when explicit inclusion/exclusion criteria are provided) ---
strict_instruction = """You are a literature review screener. Read the paper abstract, the research question, and the inclusion/exclusion criteria. Decide whether to include or exclude the paper, and give one short sentence explaining the reason based strictly on the abstract."""

strict_context = """Use only two labels: "include" or "exclude".
Rules:
1. Label as "include" ONLY if the paper's abstract directly addresses the research question and satisfies all provided criteria.
2. Label as "exclude" if the paper is on a different topic, only mentions a keyword in passing without addressing the core question, or violates any exclusion criteria.
3. Base your decision and reason strictly on the provided abstract. Do not invent facts or assume details not stated in the abstract."""

strict_examples = """Research question: How do rain, fog and snow affect computer-vision systems for driving?
Criteria: Include studies of camera or LiDAR perception for driving in bad weather. Exclude weather forecasting.
Paper: [S1] Self-driving cars struggle to detect pedestrians in heavy snow. [S2] We combine camera and LiDAR data to improve pedestrian detection in snowy weather.
Output: {"decision": "include", "reason": "It studies camera and LiDAR pedestrian detection for self-driving cars in snow."}

Research question: How do rain, fog and snow affect computer-vision systems for driving?
Criteria: Include studies of camera or LiDAR perception for driving in bad weather. Exclude weather forecasting.
Paper: [S1] We use a machine learning model to predict hourly rainfall rates from weather radar images. [S2] Our method improves storm forecasting accuracy.
Output: {"decision": "exclude", "reason": "It focuses on rainfall forecasting rather than computer-vision systems for driving."}"""

strict_output_format = """Return a JSON object with exactly two keys:
{
  "decision": "include" or "exclude",
  "reason": "One short sentence grounded in the abstract explaining the decision."
}"""

# --- Open-topic mode (when no explicit criteria are provided, e.g. general arXiv search) ---
open_instruction = """You are a literature review screener. Read the paper abstract and the research question. First write one short reason grounded strictly in the abstract, then decide "include" or "exclude"."""

open_context = """Use only two labels: "include" or "exclude".
Rules:
1. Label as "include" if the paper proposes a model, method, dataset, or study that is relevant to the research question — including specific architectures or algorithms that address a broad "how" or "can" question.
2. Label as "exclude" only if the paper is on a clearly different topic or only mentions a keyword in passing without addressing the core topic.
3. Base your reason and decision strictly on the provided abstract."""

open_examples = """Research question: How do neural networks process long sequences efficiently?
Paper: Standard self-attention scales quadratically with sequence length. We introduce LongNet, a sparse attention architecture that scales linearly and handles sequences up to millions of tokens.
Output: {"reason": "It proposes a sparse attention architecture specifically designed to process very long sequences efficiently.", "decision": "include"}

Research question: Can large language models improve clinical diagnosis in radiology?
Paper: We use a machine learning model to predict hourly rainfall rates from weather radar images. Our method improves storm forecasting accuracy.
Output: {"reason": "It focuses on rainfall forecasting rather than clinical diagnosis in radiology.", "decision": "exclude"}"""

open_output_format = """Return a JSON object with exactly two keys in this order:
{
  "reason": "One short sentence grounded in the abstract explaining how the paper relates to the research question.",
  "decision": "include" or "exclude"
}"""


def build_prompt(paper_text, research_question, criteria=""):
    if criteria and criteria.strip():
        return f"""<instruction>{strict_instruction}</instruction>
<context>{strict_context}</context>
<examples>{strict_examples}</examples>
<output_format>{strict_output_format}</output_format>
<query>Research question: {research_question}
Criteria: {criteria.strip()}
Paper: {paper_text}
Output:</query>"""

    return f"""<instruction>{open_instruction}</instruction>
<context>{open_context}</context>
<examples>{open_examples}</examples>
<output_format>{open_output_format}</output_format>
<query>Research question: {research_question}
Paper: {paper_text}
Output:</query>"""


def screen(paper_text, research_question, criteria=""):
    prompt = build_prompt(paper_text, research_question, criteria)
    tries = 0

    while tries < 3:
        output = ollama.generate(
            model="llama3.2",
            prompt=prompt,
            format="json",
            options={"num_predict": 500}
        )
        answer = read_json(output.response)

        if "decision" in answer and "reason" in answer:
            decision = answer["decision"]
            reason = answer["reason"]
            if decision in DECISIONS and type(reason) == str and reason.strip() != "":
                return {"decision": decision, "reason": reason}

        tries = tries + 1

    raise ValueError("Could not get a valid decision and reason from the LLM.")


if __name__ == "__main__":
    paper = input("Paper text: ")
    question = "How do rain, fog and snow affect computer-vision systems for driving?"
    criteria = "Include studies of camera or LiDAR perception for driving in rain, fog or snow. Exclude weather science."
    print(screen(paper, question, criteria))