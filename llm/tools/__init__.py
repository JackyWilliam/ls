"""The chat tools. Each tool is in its own file, and the router (llm/router.py) picks which one to use.

    rephrase.py    adds the researcher's follow-up to the question ("what about rain")
    summary.py     answers the question from the ranked papers only, with [1], [2] citations
    add_doi.py     checks a DOI the researcher found and adds it to the papers
    citations.py   turns the [1], [2] citations into APA, MLA or Chicago style
    export.py      saves the summary to a text file
"""
