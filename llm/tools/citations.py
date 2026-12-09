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

# Some arXiv papers have dozens or even hundreds of authors. The styles do not list them all:
# APA 7 lists up to 20 authors; with 21 or more it lists the first 19, "...", and the last one.
# Chicago (18th edition) lists up to 6; with 7 or more it lists the first 3 and "et al.".
# MLA already shortens to "et al." from 3 authors, so it needs no limit.
APA_MAX_AUTHORS = 20
CHICAGO_MAX_AUTHORS = 6
CHICAGO_SHORT_LIST = 3

# The summary tool writes "finding [1]." with a space before the bracket. The space is matched too,
# so a citation that has to be dropped does not leave "finding ." behind.
CITATION = re.compile(r"\s*\[(\d+)\]")


# ---------- small helpers for names ----------

# "Jr." and "III" come after the last name, but they are not the last name: "Robert W. Heath Jr." is "Heath".
SUFFIXES = {"jr", "jr.", "sr", "sr.", "ii", "iii", "iv"}


def split_name(full_name):
    """"Jane A. Doe" -> (["Jane", "A."], "Doe", "").
    "Laurens van der Maaten" -> (["Laurens"], "van der Maaten", "").
    "Robert W. Heath Jr." -> (["Robert", "W."], "Heath", "Jr.")."""
    parts = full_name.split()
    if not parts:
        return [], full_name, ""
    suffix = parts.pop() if len(parts) > 2 and parts[-1].lower() in SUFFIXES else ""
    # A last name can start with a small word such as "van", "de" or "von". arXiv writes those words in
    # lower case, so every lower-case word just before the last one belongs to the last name.
    # The first word always stays a first name.
    start = len(parts) - 1
    while start > 1 and parts[start - 1].islower():
        start -= 1
    return parts[:start], " ".join(parts[start:]), suffix


def last_name(full_name):
    """"Jane A. Doe" -> "Doe"."""
    return split_name(full_name)[1]


def initials(full_name):
    """"Jane A. Doe" -> "J. A."."""
    # A part such as "A." is already an initial: taking its first letter and adding "." keeps it the same.
    # A hyphenated first name keeps its hyphen: "Jean-Pierre" -> "J.-P.".
    first_names = split_name(full_name)[0]
    return " ".join("-".join(piece[0] + "." for piece in part.split("-") if piece) for part in first_names)


def last_first(full_name):
    """"Jane A. Doe" -> "Doe, Jane A."."""
    first_names, last, suffix = split_name(full_name)
    if not first_names:
        return full_name
    return last + ", " + " ".join(first_names) + (", " + suffix if suffix else "")


def end_with_period(text):
    """Adds the period that ends a part of a reference, unless the part already ends with one.
    Without this, a name ending in an initial ("Doe, Jane A.") or "n.d." would get two periods,
    and a title that is a question ("Is attention all you need?") would end in "?."."""
    return text if text.endswith((".", "?", "!")) else text + "."


def authors_of(paper):
    # arXiv always lists authors, but a paper from somewhere else may have none: it is cited as "Unknown"
    # so the summary still shows where each sentence comes from.
    names = [" ".join(name.split()) for name in paper.get("authors") or [] if name and name.strip()]
    return names or ["Unknown"]


def year_of(paper):
    return str(paper.get("year") or "").strip() or "n.d."   # "n.d." means "no date"


# ---------- in-text citations, such as (Doe et al., 2020) ----------

def in_text(paper, style):
    authors = authors_of(paper)
    year = year_of(paper)

    # One author: "Doe". Two: "Doe & Lee" (APA) or "Doe and Lee". Three or more: "Doe et al.".
    if len(authors) == 1:
        names = last_name(authors[0])
    elif len(authors) == 2:
        joiner = " & " if style == "APA" else " and "
        names = last_name(authors[0]) + joiner + last_name(authors[1])
    else:
        names = last_name(authors[0]) + " et al."

    if style == "APA":
        return f"({names}, {year})"
    if style == "MLA":
        return f"({names})"          # MLA cites the author only (and a page, which abstracts don't have)
    return f"({names} {year})"       # Chicago author-date: no comma


# ---------- one entry of the reference list ----------

def apa_name(full_name):
    """"Jane A. Doe" -> "Doe, J. A.". A one-word name such as "Aristotle" has no initials, so no comma."""
    first_initials = initials(full_name)
    if not first_initials:
        return full_name
    suffix = split_name(full_name)[2]
    return last_name(full_name) + ", " + first_initials + (", " + suffix if suffix else "")


def quoted_title(paper):
    # MLA and Chicago put the title in double quotes, so double quotes inside the title become single ones.
    return '"' + end_with_period((paper.get("title") or "Untitled").replace('"', "'")) + '"'


def reference(paper, style):
    authors = authors_of(paper)
    year = year_of(paper)
    title = paper.get("title") or "Untitled"
    link = "https://doi.org/" + paper["doi"] if paper.get("doi") else paper.get("link", "")

    if style == "APA":
        # APA: "Doe, J. A., & Lee, K." (every author, initials only, "&" before the last one)
        names = [apa_name(name) for name in authors]
        if len(names) == 1:
            name_text = names[0]
        elif len(names) <= APA_MAX_AUTHORS:
            name_text = ", ".join(names[:-1]) + ", & " + names[-1]
        else:
            # APA puts no "&" after the "...".
            name_text = ", ".join(names[:APA_MAX_AUTHORS - 1]) + ", . . . " + names[-1]
        entry = f"{end_with_period(name_text)} ({year}). {end_with_period(title)} arXiv."
        # APA puts no period after a DOI or a link, because the period could be taken as part of it.
        return f"{entry} {link}" if link else entry

    if style == "MLA":
        # MLA: one author "Doe, Jane." Two: "Doe, Jane, and Kim Lee." Three or more: "Doe, Jane, et al."
        if len(authors) == 1:
            name_text = last_first(authors[0])
        elif len(authors) == 2:
            name_text = last_first(authors[0]) + ", and " + authors[1]
        else:
            name_text = last_first(authors[0]) + ", et al."
        # MLA leaves out a date it doesn't know instead of writing "n.d.".
        date = f", {year}" if year != "n.d." else ""
        link_text = f", {link}" if link else ""
        return f"{end_with_period(name_text)} {quoted_title(paper)} arXiv{date}{link_text}."

    # Chicago: "Doe, Jane, Kim Lee, and Min Park." (first author last-name-first, the rest as written)
    if len(authors) == 1:
        name_text = last_first(authors[0])
    elif len(authors) <= CHICAGO_MAX_AUTHORS:
        others = authors[1:]
        if len(others) == 1:
            name_text = last_first(authors[0]) + ", and " + others[0]
        else:
            name_text = last_first(authors[0]) + ", " + ", ".join(others[:-1]) + ", and " + others[-1]
    else:
        name_text = last_first(authors[0]) + ", " + ", ".join(authors[1:CHICAGO_SHORT_LIST]) + ", et al."
    entry = f"{end_with_period(name_text)} {end_with_period(year)} {quoted_title(paper)} arXiv."
    return f"{entry} {link}." if link else entry


# ---------- the tool ----------

def sort_key(paper):
    # First author's last name, then first name, then the next authors the same way, then the year.
    # Comparing the authors one by one puts "Doe, J." (alone) before "Doe, J., & Lee, K.", and
    # "Wang, A." before "Wang, Z.", as all three styles want. Among the same authors, "n.d." comes last.
    return [(last_name(name).lower(), name.lower()) for name in authors_of(paper)], year_of(paper)


def format_citations(summary, papers, style="APA"):
    # The router always gives "APA", "MLA" or "Chicago", but a style typed in another case ("mla")
    # is still understood. Anything else falls back to APA, the default.
    style = next((name for name in STYLES if name.lower() == str(style).strip().lower()), "APA")

    cited = []   # the numbers of the papers the summary actually cites, each one only once

    # Replace every [n] with the in-text citation of paper n.
    def replace(match):
        number = int(match.group(1))
        if not 1 <= number <= len(papers):
            return ""                       # a number with no paper behind it is dropped
        if number not in cited:
            cited.append(number)
        # The space matched before "[n]" is put back, except at the very start of the summary.
        return (" " if match.start() > 0 else "") + in_text(papers[number - 1], style)
    text = CITATION.sub(replace, summary)

    # All three styles list the references in alphabetical order of the authors' last names.
    cited.sort(key=lambda number: sort_key(papers[number - 1]))
    heading = "Works Cited" if style == "MLA" else "References" if style == "APA" else "Bibliography"
    references = "\n".join(reference(papers[number - 1], style) for number in cited)
    return f"{text}\n\n{heading} ({style})\n{references}"


if __name__ == "__main__":
    sample = [{"title": "Seeing through snow", "authors": ["Jane A. Doe", "Kim Lee", "Min Park"],
               "year": "2020", "doi": "10.48550/arXiv.2001.00001"},
              {"title": "Cameras in rain", "authors": ["Ana Silva"], "year": "2021", "doi": "10.48550/arXiv.2101.00002"}]
    for chosen in STYLES:
        print(format_citations("Snow scatters LiDAR [1]. Rain blurs cameras [2].", sample, chosen), "\n")
