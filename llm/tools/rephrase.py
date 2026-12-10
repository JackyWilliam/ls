"""Rephrase tool: adds the researcher's follow-up message to the research question.

Function: rephrase(original_question, follow_up)

Input:
    original_question (str): the question as the researcher first said it,
        e.g. "umm so like, how do self-driving cars, you know, see the road when it snows?"
    follow_up (str): what they typed in the chat, e.g. "what about rain"

Output (str): one new question that includes both,
        e.g. "umm so like, how do self-driving cars, you know, see the road when it snows or rains?"

After this tool, the chat runs the whole search again (clean, search, screen, rank) with the new question.
Raises ValueError if the LLM's answer can't be used.
Test it (from the project folder): python3 -m llm.tools.rephrase
"""
import ollama

from llm.utils import read_json

# The prompt has the same parts as every other tool in this project.
instruction = """You help a researcher change their research question. Combine the original question
and the follow-up into ONE question."""

context = """Keep the original wording and add the follow-up to it. Do not answer the question."""

examples = """Original question: how do self-driving cars see the road when it snows?
Follow-up: what about rain
Output: {"question": "how do self-driving cars see the road when it snows or rains?"}"""

output_format = """Return only JSON: {"question": "..."}"""


def build_prompt(original_question, follow_up):
    return f"""<instruction>{instruction}</instruction>
<context>{context}</context>
<examples>{examples}</examples>
<output_format>{output_format}</output_format>
<query>Original question: {original_question}
Follow-up: {follow_up}
Output:</query>"""


def rephrase(original_question, follow_up):
    # Three tries, like every other tool in this project.
    # The new question must be real text, and at least half as long as the original:
    # a much shorter answer means the LLM threw parts of the question away.
    prompt = build_prompt(original_question, follow_up)
    for _ in range(3):
        # The user's follow-up is rewritten into the question they see next, so this uses ollama.chat() as the
        # course requires wherever the user talks to the LLM.
        output = ollama.chat(model="llama3.2", messages=[{"role": "user", "content": prompt}], format="json")
        question = read_json(output["message"]["content"]).get("question")
        if isinstance(question, str) and len(question.strip()) >= len(original_question.strip()) // 2:
            return " ".join(question.split())
    raise ValueError("The model did not return a new question")


if __name__ == "__main__":
    original = "umm so like, how do self-driving cars, you know, see the road when it snows?"
    print(rephrase(original, input("Follow-up: ")))
