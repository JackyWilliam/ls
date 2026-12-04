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

instruction = """You are a literature review screener. Read the paper abstract, the research question, and any inclusion/exclusion criteria. Decide whether to include or exclude the paper, and give one short sentence explaining the reason based strictly on the abstract."""

context = """Use only two labels: "include" or "exclude".
Rules:
1. Label as "include" ONLY if the paper's abstract directly addresses the research question (and satisfies all provided criteria, if any).
2. Label as "exclude" if the paper is on a different topic, only mentions a keyword in passing without addressing the core question, or violates any exclusion criteria.
3. Base your decision and reason strictly on the provided abstract. Do not invent facts or assume details not stated in the abstract."""

examples = """Research question: How do rain, fog and snow affect computer-vision systems for driving?
Criteria: Include studies of camera or LiDAR perception for driving in bad weather. Exclude weather forecasting.
Paper: [S1] Self-driving cars struggle to detect pedestrians in heavy snow. [S2] We combine camera and LiDAR data to improve pedestrian detection in snowy weather.
Output: {"decision": "include", "reason": "It studies camera and LiDAR pedestrian detection for self-driving cars in snow."}

Research question: How do rain, fog and snow affect computer-vision systems for driving?
Criteria: Include studies of camera or LiDAR perception for driving in bad weather. Exclude weather forecasting.
Paper: [S1] We use a machine learning model to predict hourly rainfall rates from weather radar images. [S2] Our method improves storm forecasting accuracy.
Output: {"decision": "exclude", "reason": "It focuses on rainfall forecasting rather than computer-vision systems for driving."}

Research question: Can large language models improve clinical diagnosis in radiology?
Criteria: Include papers that directly address the research question; exclude unrelated papers.
Paper: [S1] We evaluate GPT-4 on 500 chest X-ray reports to measure diagnostic accuracy compared to radiologists. [S2] The model improves triage speed for common lung conditions.
Output: {"decision": "include", "reason": "It directly evaluates an LLM's diagnostic performance on radiology chest X-ray reports."}"""

output_format = """Return a JSON object with exactly two keys:
{
  "decision": "include" or "exclude",
  "reason": "One short sentence grounded in the abstract explaining the decision."
}"""


def build_prompt(paper_text, research_question, criteria=""):
    effective_criteria = (
        criteria.strip()
        if criteria and criteria.strip()
        else "Include papers that directly address the research question; exclude unrelated papers."
    )
    prompt = f"""<instruction>{instruction}</instruction>
<context>{context}</context>
<examples>{examples}</examples>
<output_format>{output_format}</output_format>
<query>Research question: {research_question}
Criteria: {effective_criteria}
Paper: {paper_text}
Output:</query>"""
    return prompt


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