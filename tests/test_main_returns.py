"""answer_request returns what it prints, so a caller other than the terminal (the web page) can show it.

Every LLM call and every arXiv request is replaced with a fixed answer, so these tests need neither Ollama
nor the network.
"""
import contextlib
import io
import unittest
from unittest.mock import patch

import arxiv_api
import main


def make_paper(arxiv_id, title, abstract):
    return {"title": title, "abstract": abstract, "numbered_abstract": arxiv_api.format_numbered_abstract(abstract),
            "link": f"http://arxiv.org/abs/{arxiv_id}v1", "doi": f"10.48550/arXiv.{arxiv_id}",
            "arxiv_id": f"{arxiv_id}v1", "authors": ["Jane Doe"], "year": "2021"}


FOUND = [
    make_paper("2001.00001", "Cars seeing lanes in snow", "Cars lose lanes in snow. We fuse camera and lidar."),
    make_paper("2001.00002", "Lidar snow filtering for cars", "Snow adds noise to lidar on cars. We filter it."),
    make_paper("2001.00003", "Radar for cars in snow", "Radar works in snow for cars. We test it."),
    make_paper("2001.00004", "Snow simulation for cars", "We simulate snow for cars. Perception improves."),
    make_paper("2001.00005", "Cars and snow in cities", "City cars face snow. We study it."),
]
UNFIT = make_paper("1706.03762", "Attention Is All You Need", "We propose the transformer. It uses attention.")
PARTS = [{"name": "cars", "words": ["cars"]}, {"name": "snow", "words": ["snow"]}]


def verify_doi(doi):
    if "1706.03762" in doi:
        return dict(UNFIT)
    if "2001.00002" in doi:
        return dict(FOUND[1])
    return None


def screen(numbered_abstract, question, criteria):
    if "transformer" in numbered_abstract:
        return {"decision": "exclude", "reason": "It is about something else."}
    return {"decision": "include", "reason": "It fits."}


def explain(paper_text, audience):
    if "Radar" in paper_text:
        raise ValueError("no usable answer")
    return {"explanation": "Plain words.", "quote": "Cars lose lanes in snow."}


def extract(paper_text):
    return {"task": {"value": "lane finding", "quote": "Cars lose lanes in snow."},
            "data": {"value": "", "quote": ""}}


class AnswerRequestReturnsTests(unittest.TestCase):
    def setUp(self):
        patches = [
            patch.object(main, "clean_question", lambda question: "How do cars see in snow?"),
            patch.object(main, "question_parts", lambda question: PARTS),
            patch.object(main, "build_queries", lambda question: ["cars snow"]),
            patch.object(main.arxiv_api, "search_arxiv", lambda query, max_results=15: [dict(p) for p in FOUND]),
            patch.object(main.arxiv_api, "verify_doi", verify_doi),
            patch.object(main, "screen", screen),
            patch.object(main, "explain", explain),
            patch.object(main, "summarize", lambda paper_text: "- First point. [S1]"),
            patch.object(main, "extract", extract),
        ]
        for item in patches:
            item.start()
            self.addCleanup(item.stop)

    def answer(self, request):
        # The command line output is checked elsewhere; here only the returned dict matters.
        with contextlib.redirect_stdout(io.StringIO()):
            return main.answer_request(request)

    def test_each_paper_carries_what_describe_printed(self):
        state = self.answer({"question": "umm snow?", "papers": []})

        first = next(paper for paper in state["papers"] if paper["arxiv_id"] == "2001.00001v1")
        self.assertEqual(first["description"], {
            "explanation": "Plain words.", "quote": "Cars lose lanes in snow.",
            "key_points": "- First point. [S1]",
            # Only the details the command line prints: "data" has no value, so it is left out.
            "details": {"task": {"value": "lane finding", "quote": "Cars lose lanes in snow."}}})
        radar = next(paper for paper in state["papers"] if paper["arxiv_id"] == "2001.00003v1")
        self.assertIsNone(radar["description"]["explanation"])
        self.assertIsNone(radar["description"]["quote"])
        self.assertEqual(radar["description"]["key_points"], "- First point. [S1]")

    def test_recommended_paper_reports_are_returned(self):
        state = self.answer({"question": "umm snow?", "papers": [
            "10.48550/arXiv.1706.03762", "10.48550/arXiv.2101.99999", "10.48550/arXiv.2001.00002"]})

        unfit, broken, fits = state["reports"]
        self.assertEqual(unfit["status"], "unfit")
        self.assertEqual(unfit["title"], "Attention Is All You Need")
        self.assertIn("say nothing about", unfit["reason"])
        self.assertIsNone(unfit["position"])
        self.assertEqual(broken["status"], "broken")
        self.assertIn("no paper exists", broken["note"])
        self.assertIsNone(broken["title"])
        self.assertEqual(fits["status"], "fits")
        self.assertEqual(state["papers"][fits["position"] - 1]["arxiv_id"], "2001.00002v1")
        self.assertTrue(state["arxiv_complete"])
        self.assertIsNone(state["analysis"])

    def test_a_search_cut_short_by_arxiv_is_flagged(self):
        calls = []

        def search(query, max_results=15):
            calls.append(query)
            if len(calls) > 1:
                raise arxiv_api.ArxivAPIError("HTTP 429")
            return [dict(p) for p in FOUND[:2]]

        with patch.object(main.arxiv_api, "search_arxiv", search):
            state = self.answer({"question": "umm snow?", "papers": []})

        self.assertFalse(state["arxiv_complete"])

    def test_compare_and_synthesis_results_are_returned(self):
        with patch.object(main, "compare_papers", lambda question, papers, groups: "Shared findings:\n- A. [P1:S1; P2:S1]"):
            compared = self.answer({"question": "umm snow?", "papers": [], "mode": "compare",
                                    "selected_papers": ["10.48550/arXiv.2001.00001", "10.48550/arXiv.2001.00002"]})
        with patch.object(main, "summarize_papers", lambda question, papers: "- Snow is hard. [1] [2]"):
            synthesis = self.answer({"question": "umm snow?", "papers": [], "mode": "synthesis", "selected_papers": [1, 2]})

        self.assertEqual(compared["analysis"], {"mode": "compare", "heading": "CROSS-PAPER ANALYSIS",
                                                "text": "Shared findings:\n- A. [P1:S1; P2:S1]", "error": None})
        self.assertEqual(synthesis["analysis"]["heading"], "MULTI-PAPER SYNTHESIS")
        self.assertEqual(synthesis["analysis"]["text"], "- Snow is hard. [1] [2]")

    def test_an_analysis_that_could_not_run_says_why(self):
        too_few = self.answer({"question": "umm snow?", "papers": [], "mode": "compare", "selected_papers": ["9999.99999"]})
        with patch.object(main, "compare_papers", side_effect=ValueError("no usable analysis")):
            failed = self.answer({"question": "umm snow?", "papers": [], "mode": "compare", "selected_papers": [1, 2]})

        self.assertEqual(too_few["analysis"]["error"], "Cross-paper analysis needs at least two valid selected papers.")
        self.assertIsNone(too_few["analysis"]["text"])
        self.assertEqual(failed["analysis"]["error"],
                         "The selected papers could not be analyzed together: no usable analysis")


if __name__ == "__main__":
    unittest.main()
