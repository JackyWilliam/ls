"""arXiv API search and DOI verification utilities for LitScout."""

import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

ARXIV_API_URL = "https://export.arxiv.org/api/query"
ATOM_NS = {"atom": "http://www.w3.org/2005/Atom"}
_LAST_REQUEST_TIME = 0.0


class ArxivAPIError(RuntimeError):
    """Raised when the arXiv API fails due to timeout, HTTP 429, or network error."""


def format_numbered_abstract(abstract: str) -> str:
    """Split a plain abstract into [S1], [S2], ... lines for summarizer/explainer."""
    clean = " ".join(abstract.split())
    if not clean:
        return ""
    sentences = re.split(r"(?<=[.!?])\s+", clean)
    return "\n".join(f"[S{i}] {s}" for i, s in enumerate(sentences, start=1) if s.strip())


def extract_arxiv_id(raw_value: str) -> str | None:
    """Extract an arXiv ID from a DOI, URL, or raw ID string."""
    if not isinstance(raw_value, str):
        return None
    text = raw_value.strip()

    # Match modern arXiv IDs (e.g. 1706.03762, 2101.99999v2)
    match = re.search(r"(\d{4}\.\d{4,5}(?:v\d+)?)", text)
    if match:
        return match.group(1)

    # Match legacy arXiv IDs (e.g. cs/0112017)
    legacy = re.search(r"([a-z\-]+(?:\.[A-Z]{2})?/\d{7}(?:v\d+)?)", text, re.IGNORECASE)
    if legacy:
        return legacy.group(1)

    return None


def _parse_entry(entry: ET.Element) -> dict | None:
    """Parse one Atom <entry> element into a standardized paper dict."""
    title_el = entry.find("atom:title", ATOM_NS)
    summary_el = entry.find("atom:summary", ATOM_NS)
    id_el = entry.find("atom:id", ATOM_NS)

    if title_el is None or summary_el is None or id_el is None:
        return None

    title = " ".join((title_el.text or "").split())
    abstract = " ".join((summary_el.text or "").split())
    link = (id_el.text or "").strip()

    # arXiv returns an error entry titled "Error" when an ID is invalid
    if not title or title.lower() == "error" or not abstract:
        return None

    arxiv_id = extract_arxiv_id(link) or ""
    base_id = re.sub(r"v\d+$", "", arxiv_id)
    doi = f"10.48550/arXiv.{base_id}" if base_id else ""

    # The authors and the year are needed to write citations (APA, MLA, Chicago).
    # Each <author> holds a <name> such as "Jane Doe". <published> starts with the year: "2017-06-12T...".
    authors = []
    for author_el in entry.findall("atom:author", ATOM_NS):
        name_el = author_el.find("atom:name", ATOM_NS)
        if name_el is not None and (name_el.text or "").strip():
            authors.append(" ".join(name_el.text.split()))
    published_el = entry.find("atom:published", ATOM_NS)
    year = (published_el.text or "")[:4] if published_el is not None else ""

    return {
        "title": title,
        "abstract": abstract,
        "numbered_abstract": format_numbered_abstract(abstract),
        "link": link,
        "doi": doi,
        "arxiv_id": arxiv_id,
        "authors": authors,
        "year": year,
    }


def _fetch_xml(params: dict, timeout: int = 30, max_retries: int = 4) -> ET.Element:
    """Send a GET request to the arXiv API with rate-limiting, timeout, and retries.

    Raises ArxivAPIError if all attempts fail.
    """
    global _LAST_REQUEST_TIME
    url = f"{ARXIV_API_URL}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": "LitScout/1.0"})

    last_error = None
    for attempt in range(max_retries):
        elapsed = time.time() - _LAST_REQUEST_TIME
        if elapsed < 3.0:
            time.sleep(3.0 - elapsed)

        try:
            _LAST_REQUEST_TIME = time.time()
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = resp.read()
            return ET.fromstring(data)
        except urllib.error.HTTPError as e:
            last_error = e
            if e.code in (429, 500, 502, 503, 504) and attempt < max_retries - 1:
                retry_after = e.headers.get("Retry-After") if e.headers else None
                wait = float(retry_after) if retry_after and retry_after.isdigit() else 5.0 * (attempt + 1)
                time.sleep(wait)
                continue
            raise ArxivAPIError(f"arXiv API HTTP {e.code}: {e.reason}") from e
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            last_error = e
            if attempt < max_retries - 1:
                time.sleep(3.0 * (attempt + 1))
                continue
            raise ArxivAPIError(f"arXiv API request failed after {max_retries} tries: {e}") from e
        except ET.ParseError as e:
            raise ArxivAPIError(f"arXiv API returned invalid XML: {e}") from e

    raise ArxivAPIError(f"arXiv API failed after {max_retries} tries: {last_error}")


def verify_doi(paper_input) -> dict | None:
    """Verify a user-supplied paper (DOI string or dict with 'doi') against arXiv.

    Returns a standardized paper dict if real, or None if the DOI is invalid / not found.
    Raises ArxivAPIError if the arXiv API request itself fails.
    """
    if isinstance(paper_input, dict):
        raw_doi = paper_input.get("doi", "")
    elif isinstance(paper_input, str):
        raw_doi = paper_input
    else:
        return None

    arxiv_id = extract_arxiv_id(raw_doi)
    if not arxiv_id:
        return None

    root = _fetch_xml({"id_list": arxiv_id})
    entry = root.find("atom:entry", ATOM_NS)
    if entry is None:
        return None

    return _parse_entry(entry)


def search_arxiv(query: str, max_results: int = 15) -> list[dict]:
    """Search arXiv for papers matching the query string.

    Returns a list of paper dicts (empty list if genuinely no matches).
    Raises ArxivAPIError if the arXiv API request itself fails.
    """
    words = query.split()
    if not words:
        return []

    search_expr = " AND ".join(f"all:{w}" for w in words)
    root = _fetch_xml({
        "search_query": search_expr,
        "start": 0,
        "max_results": max_results,
    })

    papers = []
    for entry in root.findall("atom:entry", ATOM_NS):
        parsed = _parse_entry(entry)
        if parsed:
            papers.append(parsed)
    return papers