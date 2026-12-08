"""Citations tool: turns the generic [1], [2] citations of a summary into APA, MLA or Chicago style.

Function: format_citations(summary, papers, style="APA")

Input:
    summary (str): the summary from summary.py, with citations like [1] and [2].
                   [1] means papers[0], [2] means papers[1], and so on.
    papers (list of dict): the ranked papers. Each has "title", "authors" (list of names), "year" and "doi".
    style (str): "APA" (the default), "MLA" or "Chicago".

Output (str): the summary with in-text citations in that style, then a list of references.
    APA:      ... in snow (Smith et al., 2020).        Smith, J., Lee, K., & Park, M. (2020). Title. arXiv. https://doi.org/...
    MLA:      ... in snow (Smith et al.).              Smith, John, et al. "Title." arXiv, 2020, https://doi.org/...
    Chicago:  ... in snow (Smith et al. 2020).         Smith, John, Kim Lee, and Min Park. 2020. "Title." arXiv. https://doi.org/...

No LLM is used here: citation styles are fixed rules, so plain Python is more reliable.
The summary is never changed, so the style can be changed again and again.
Test it (from the project folder): python3 -m llm.tools.citations
"""
import re

STYLES = ["APA", "MLA", "Chicago"]


# ---------- small helpers for names ----------

def last_name(full_name):
    """"Jane A. Doe" -> "Doe"."""
    # TODO
    raise NotImplementedError


def initials(full_name):
    """"Jane A. Doe" -> "J. A."."""
    # TODO
    raise NotImplementedError


def last_first(full_name):
    """"Jane A. Doe" -> "Doe, Jane A."."""
    # TODO
    raise NotImplementedError


# ---------- in-text citations, such as (Doe et al., 2020) ----------

def in_text(paper, style):
    # One author: "Doe". Two: "Doe & Lee" (APA) or "Doe and Lee". Three or more: "Doe et al.".
    # TODO
    raise NotImplementedError


# ---------- one entry of the reference list ----------

def reference(paper, style):
    # APA: "Doe, J. A., & Lee, K." (every author, initials only, "&" before the last one)
    # MLA: one author "Doe, Jane." Two: "Doe, Jane, and Kim Lee." Three or more: "Doe, Jane, et al."
    # Chicago: "Doe, Jane, Kim Lee, and Min Park." (first author last-name-first, the rest as written)
    # TODO
    raise NotImplementedError


# ---------- the tool ----------

def format_citations(summary, papers, style="APA"):
    # Replace every [n] with the in-text citation of paper n.
    # All three styles list the references in alphabetical order of the first author's last name.
    # TODO
    raise NotImplementedError


if __name__ == "__main__":
    sample = [{"title": "Seeing through snow", "authors": ["Jane A. Doe", "Kim Lee", "Min Park"],
               "year": "2020", "doi": "10.48550/arXiv.2001.00001"},
              {"title": "Cameras in rain", "authors": ["Ana Silva"], "year": "2021", "doi": "10.48550/arXiv.2101.00002"}]
    for chosen in STYLES:
        print(format_citations("Snow scatters LiDAR [1]. Rain blurs cameras [2].", sample, chosen), "\n")
