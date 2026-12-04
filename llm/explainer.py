"""LS.6 Explainer: explains a paper to a reader who is not an expert, with one quote as evidence.

Function: explain(paper_text, audience)

Input:
    paper_text (str): the paper's abstract, one numbered sentence per line ([S1], [S2], ...).
    audience (str): who will read the explanation, such as "a high school student".

Output (dict):
    explanation (str): two to four short sentences in plain words, with no new facts.
    quote (str): the sentence of the paper that the explanation leans on most,
                 copied word for word (without the [S1] tag).
    Sample: {"explanation": "Cameras on self-driving cars see badly in fog. ...",
             "quote": "Cameras fail in fog."}

Raises ValueError if the LLM's answer can't be used.
Test it: python3 llm/explainer.py      Score it: python3 score.py explainer
"""
import ollama

if __package__:
    from .utils import read_json
else:
    from utils import read_json

instruction ="""You are a science communicator who explains academic research papers to non-experts in plain, everyday language. Given a paper's abstract and a target audience, write a short, accurate explanation tailored to that audience and select the single most important sentence from the paper as an exact supporting quote."""

context = """Rules you must strictly follow:
1. Plain language & length: Write the "explanation" in 2 to 4 short, clear sentences (between 20 and 80 words total) that the specified audience can easily understand. Avoid jargon.
2. No new facts: Base your explanation strictly on the facts stated in the provided paper. Do not invent numbers, outside background, or conclusions not in the text.
3. Exact quote without tags: The "quote" must be ONE complete sentence copied character-for-character from the paper. Remove the sentence tag (such as [S1], [S2], etc.) and any leading/trailing spaces. Do not paraphrase or change punctuation."""


examples ="""Example 1:
Audience: a high school student
Paper:
[S1] Drinking caffeine late in the afternoon delays the release of melatonin, the hormone that signals sleep.
[S2] In a controlled trial with 40 adults, consuming 200 mg of caffeine six hours before bedtime reduced total sleep time by over one hour.
[S3] Avoiding afternoon coffee can therefore significantly improve sleep quality.
Output:
{"explanation": "Having caffeine late in the day blocks a natural hormone that tells your body it is time to sleep. A study of 40 adults showed that having caffeine six hours before bed cut their sleep by more than an hour. Skipping afternoon coffee is an easy way to sleep better.", "quote": "In a controlled trial with 40 adults, consuming 200 mg of caffeine six hours before bedtime reduced total sleep time by over one hour."}

Example 2:
Audience: a high school student
Paper:
[S1] Traditional concrete production releases large amounts of carbon dioxide into the atmosphere.
[S2] Researchers mixed volcanic ash into cement to lower the heat needed during manufacturing.
[S3] This new blend cuts carbon emissions by 30% while keeping buildings just as strong.
Output:
{"explanation": "Making regular concrete creates a lot of greenhouse gas pollution. Scientists found that adding volcanic ash to the mix lets them make cement at lower temperatures. This reduces pollution by 30% without making the concrete any weaker.", "quote": "This new blend cuts carbon emissions by 30% while keeping buildings just as strong."}"""

output_format = """Return ONLY a valid JSON object with exactly two string keys:
{
  "explanation": "2 to 4 short sentences in plain words (10 to 100 words).",
  "quote": "Exact sentence copied word for word from the paper without the [S#] tag."
}"""


def build_prompt(paper_text, audience):
    prompt = f"""<instruction>{instruction}</instruction>
<context>{context}</context>
<examples>{examples}</examples>
<output_format>{output_format}</output_format>
<query>Audience: {audience}
Paper:
{paper_text}
Output:</query>"""
    return prompt


def explain(paper_text, audience):
    # TODO: write this function. The docstring at the top of this file is the contract.
    # 1. build_prompt(...), call
    #    ollama.generate(model="llama3.2", prompt=prompt, format="json", options={"num_predict": 500}),
    #    and read the answer with read_json.
    # 2. Check it: explanation is a str that is not empty, and quote is a str that is not empty and is in paper_text, word for word.
    #    Ask again (up to 3 tries) if it fails, then raise ValueError.
    # 3. Return {"explanation": ..., "quote": ...}.
    prompt = build_prompt(paper_text, audience)

    for _ in range(3):
        output = ollama.generate(
            model="llama3.2",
            prompt=prompt,
            format="json",
            options={"num_predict": 500},
        )
        answer = read_json(output.response)

        if not isinstance(answer, dict):
            continue

        explanation = answer.get("explanation")
        quote = answer.get("quote")

        if not isinstance(explanation, str) or not isinstance(quote, str):
            continue

        explanation = explanation.strip()
        quote = quote.strip()

        # Check non-empty, word count (10-100 words per README), and exact substring match
        word_count = len(explanation.split())
        if (
            explanation
            and quote
            and not quote.startswith("[S")
            and 10 <= word_count <= 100
            and quote in paper_text
        ):
            return {"explanation": explanation, "quote": quote}
        
    raise ValueError("LLM failed to produce a valid explanation and exact quote after 3 tries.")


if __name__ == "__main__":
    paper = "[S1] Cameras fail in fog.\n[S2] We test a LiDAR detector on 300 foggy scenes.\n[S3] It finds 20% more cars."
    print(explain(paper, "a high school student")) 
