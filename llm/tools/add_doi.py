"""Add-DOI tool: checks a paper the researcher found on their own, and adds it to the ranked papers.

Function: add_doi(message, question, papers, add_anyway=None)

Input:
    message (str): the chat message with the DOI or arXiv ID in it, e.g. "add 10.48550/arXiv.1706.03762"
    question (str): the research question.
    papers (list of dict): the ranked papers. A paper that is accepted is added to the end of this list.
    add_anyway (bool or None): what to do with a paper that does not fit. None (the command line): ask the
        researcher "yes or no". True: add it without asking. False: leave it out and say why, without asking
        (the web page asks the researcher itself, then calls again with True).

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


def add_doi(message, question, papers, add_anyway=None):
    # Step 1: find the ID. extract_arxiv_id finds "1706.03762" inside any text, a DOI or a link.
    # Only ONE DOI is added per message: extract_arxiv_id returns the first ID it finds, so in
    # "add 1706.03762 and 2005.14165" the second ID is simply ignored.
    arxiv_id = arxiv_api.extract_arxiv_id(message)
    if not arxiv_id:
        return "I could not find a DOI or an arXiv ID in your message. Try: add 10.48550/arXiv.1706.03762"

    # Don't add the same paper twice (v1 and v2 of a paper count as the same paper).
    for paper in papers:
        if paper["arxiv_id"].split("v")[0] == arxiv_id.split("v")[0]:
            return f"That paper is already in the list: {paper['title']}"

    # Step 2: does the paper exist?
    try:
        paper = arxiv_api.verify_doi(arxiv_id)
    except arxiv_api.ArxivAPIError:
        return "arXiv did not answer, so I could not check that DOI. Please try again later."
    if paper is None:
        return f"arXiv has no paper with the ID {arxiv_id}. The DOI is broken: no paper exists."

    # Step 3: does the paper fit the question? The screener reads the paper's own abstract.
    try:
        answer = screen(paper["numbered_abstract"], question, CRITERIA)
    except ValueError:
        answer = {"decision": "exclude", "reason": "The screener could not judge this paper."}

    # Step 4: a good fit is added straight away. A bad fit is added only if the researcher says yes.
    if answer["decision"] != "include" and add_anyway is None:
        print(f"\n{paper['title']} does not seem to fit your question. {answer['reason']}")
        try:
            reply = input("Do you want to add it anyway? (yes or no): ").strip().lower()
        except EOFError:
            reply = "no"   # no one is typing (input comes from a file): leave the paper out
        if reply not in ("yes", "y"):
            return "OK, I left that paper out."
    elif answer["decision"] != "include" and not add_anyway:
        # The caller asks the researcher itself (the web page shows an "Add it anyway" button), so the
        # reason is returned instead of printed, and nobody is asked here.
        return f"{paper['title']} does not seem to fit your question. {answer['reason']} I left it out."

    paper["recommended"] = True   # marks it as a paper the researcher chose
    papers.append(paper)
    return f"Added as number {len(papers)}: {paper['title']} ({paper['link']})"


if __name__ == "__main__":
    my_papers = []
    print(add_doi(input("Message with a DOI: "), "How do transformers process language?", my_papers))
