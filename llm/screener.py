"""LS.1 Screener: decides if a paper fits the research question.

Function: screen(paper_text, research_question, criteria)

Input:
    paper_text (str): the paper's abstract, one numbered sentence per line ([S1], [S2], ...).
    research_question (str): the question the review is about.
    criteria (str): which studies to include and which to exclude.
    Sample: "[S1] We detect cars in fog with a camera and LiDAR. [S2] ...",
            "How do rain, fog and snow affect computer-vision systems for driving?",
            "Include studies of camera, LiDAR or other sensor perception for driving ..."

Output (dict):
    decision (str): include or exclude.
    reason (str): one short sentence that names the criterion used.
    Sample: {"decision": "include", "reason": "It studies camera and LiDAR perception for driving in fog."}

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

instruction = """You are a literature review screener. Read the paper abstract, the research question, and the criteria. Decide whether to include or exclude the paper, and give one short sentence explaining the reason."""

context = """Use only two labels: "include" or "exclude".
To be "include", a paper must meet ALL of these:
1. It is about driving, vehicles, or autonomous driving.
2. It studies computer vision or sensor perception (such as camera, LiDAR, radar, thermal, or infrared imaging).
3. It deals with rain, fog, or snow.

Label as "exclude" if:
- It is about weather science, meteorology, clouds, or rainfall forecasting, even if it mentions radar, rain, or fog.
- It is about radio, wireless networks, satellites, or optical communication links, even if it mentions rain attenuation or fog.
- It is not about sensor perception for driving."""

examples = """Paper: [S1] Self-driving cars struggle to detect pedestrians in heavy snow. [S2] We combine camera and LiDAR data to improve pedestrian detection in snowy weather.
Output: {"decision": "include", "reason": "It studies camera and LiDAR perception for self-driving cars in snow."}

Paper: [S1] We use a new machine learning model to predict hourly rainfall rates from weather radar images. [S2] Our method improves storm forecasting accuracy.
Output: {"decision": "exclude", "reason": "It is a weather-science study about rainfall forecasting, not driving perception."}

Paper: [S1] Heavy rain causes signal loss in 5G wireless links. [S2] We design a power control method to keep satellite and radio communication stable during rain.
Output: {"decision": "exclude", "reason": "It is a radio and satellite communication study, not driving perception."}"""

output_format = """Return a JSON object with exactly two keys:
{
  "decision": "include" or "exclude",
  "reason": "One short sentence naming the criterion used."
}"""


def build_prompt(paper_text, research_question, criteria):
    prompt = f"""<instruction>{instruction}</instruction>
<context>{context}
Research question: {research_question}
Criteria: {criteria}</context>
<examples>{examples}</examples>
<output_format>{output_format}</output_format>
<query>Paper: {paper_text}
Output:</query>"""
    return prompt


def screen(paper_text, research_question, criteria):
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