"""Add-DOI tool: checks a paper the researcher found on their own, and adds it to the ranked papers.

Function: add_doi(message, question, papers)

Input:
    message (str): the chat message with the DOI or arXiv ID in it, e.g. "add 10.48550/arXiv.1706.03762"
    question (str): the research question.
    papers (list of dict): the ranked papers. A paper that is accepted is added to the end of this list.

Output (str): what to tell the researcher, e.g. "Added: Attention Is All You Need".

Steps:
    1. Find the arXiv ID in the message. Only the first one is used: any other DOIs are ignored.
    2. Look it up on arXiv. If there is no such paper, say the DOI is broken.
    3. Ask the screener (llm/screener.py) if the paper fits the question.
    4. If it fits, add it. If it does not fit, tell the researcher why and ask "yes or no":
       yes -> add it anyway, no -> leave it out.
Test it (from the project folder): python3 -m llm.tools.add_doi
"""
import arxiv_api
from llm.screener import screen

# The same strict criteria main.py uses. Without criteria the screener is loose: in a test it accepted
# "Attention Is All You Need" for a question about self-driving cars in snow.
CRITERIA = ("Include only papers whose own subject is what the research question asks about. "
            "Exclude papers that only share a word with the question, such as a name or an acronym.")


def add_doi(message, question, papers):
    # Step 1: find the ID. extract_arxiv_id finds "1706.03762" inside any text, a DOI or a link.
    # Only ONE DOI is added per message: extract_arxiv_id returns the first ID it finds, so in
    # "add 1706.03762 and 2005.14165" the second ID is simply ignored.
    # Don't add the same paper twice (v1 and v2 of a paper count as the same paper).
    # Step 2: does the paper exist?
    # Step 3: does the paper fit the question? The screener reads the paper's own abstract.
    # Step 4: a good fit is added straight away. A bad fit is added only if the researcher says yes.
    # TODO
    raise NotImplementedError


if __name__ == "__main__":
    my_papers = []
    print(add_doi(input("Message with a DOI: "), "How do transformers process language?", my_papers))
