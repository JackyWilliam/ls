import unittest
from unittest.mock import patch

import arxiv_api
from llm.tools.add_doi import add_doi


def make_paper(arxiv_id="1706.03762v7", title="Attention Is All You Need"):
    return {"title": title, "abstract": "An abstract.", "numbered_abstract": "[S1] An abstract.",
            "link": f"http://arxiv.org/abs/{arxiv_id}", "doi": "10.48550/arXiv." + arxiv_id.split("v")[0],
            "arxiv_id": arxiv_id, "authors": ["Ashish Vaswani"], "year": "2017"}


INCLUDE = {"decision": "include", "reason": "It is about the question."}
EXCLUDE = {"decision": "exclude", "reason": "It is about something else."}


class AddDoiTests(unittest.TestCase):
    @patch("llm.tools.add_doi.screen", return_value=INCLUDE)
    @patch("llm.tools.add_doi.arxiv_api.verify_doi")
    def test_a_good_fit_is_added_straight_away(self, verify_doi, screen):
        verify_doi.return_value = make_paper()
        papers = []

        reply = add_doi("add 10.48550/arXiv.1706.03762", "How do transformers work?", papers)

        self.assertEqual(len(papers), 1)
        self.assertTrue(papers[0]["recommended"])
        self.assertIn("Added as number 1", reply)

    def test_a_message_without_an_id_adds_nothing(self):
        papers = []
        reply = add_doi("please add my favourite paper", "q", papers)
        self.assertEqual(papers, [])
        self.assertIn("could not find", reply)

    @patch("llm.tools.add_doi.screen")
    @patch("llm.tools.add_doi.arxiv_api.verify_doi", return_value=None)
    def test_a_broken_doi_is_reported_and_not_screened(self, verify_doi, screen):
        papers = []
        reply = add_doi("add 10.48550/arXiv.9999.99999", "q", papers)
        self.assertEqual(papers, [])
        self.assertIn("broken", reply)
        screen.assert_not_called()

    @patch("llm.tools.add_doi.arxiv_api.verify_doi", side_effect=arxiv_api.ArxivAPIError("down"))
    def test_an_arxiv_error_is_not_called_a_broken_doi(self, verify_doi):
        papers = []
        reply = add_doi("add 1706.03762", "q", papers)
        self.assertEqual(papers, [])
        self.assertNotIn("broken", reply)

    @patch("llm.tools.add_doi.screen")
    @patch("llm.tools.add_doi.arxiv_api.verify_doi")
    def test_a_paper_already_in_the_list_is_not_added_again(self, verify_doi, screen):
        papers = [make_paper("1706.03762v1")]   # v1 in the list, v7 in the message
        reply = add_doi("add 1706.03762v7", "q", papers)
        self.assertEqual(len(papers), 1)
        self.assertIn("already in the list", reply)
        verify_doi.assert_not_called()

    @patch("llm.tools.add_doi.screen", return_value=INCLUDE)
    @patch("llm.tools.add_doi.arxiv_api.verify_doi")
    def test_only_the_first_id_in_a_message_is_used(self, verify_doi, screen):
        verify_doi.return_value = make_paper()
        add_doi("add 1706.03762 and 2005.14165", "q", [])
        verify_doi.assert_called_once_with("1706.03762")

    @patch("builtins.input", return_value="no")
    @patch("llm.tools.add_doi.screen", return_value=EXCLUDE)
    @patch("llm.tools.add_doi.arxiv_api.verify_doi")
    def test_a_bad_fit_is_left_out_when_the_researcher_says_no(self, verify_doi, screen, ask):
        verify_doi.return_value = make_paper()
        papers = []
        reply = add_doi("add 1706.03762", "q", papers)
        self.assertEqual(papers, [])
        self.assertIn("left that paper out", reply)

    @patch("builtins.input", return_value="yes")
    @patch("llm.tools.add_doi.screen", return_value=EXCLUDE)
    @patch("llm.tools.add_doi.arxiv_api.verify_doi")
    def test_a_bad_fit_is_added_when_the_researcher_says_yes(self, verify_doi, screen, ask):
        verify_doi.return_value = make_paper()
        papers = []
        add_doi("add 1706.03762", "q", papers)
        self.assertEqual(len(papers), 1)

    @patch("builtins.input", return_value="yes")
    @patch("llm.tools.add_doi.screen", side_effect=ValueError("no answer"))
    @patch("llm.tools.add_doi.arxiv_api.verify_doi")
    def test_a_screener_failure_counts_as_a_bad_fit(self, verify_doi, screen, ask):
        verify_doi.return_value = make_paper()
        papers = []
        add_doi("add 1706.03762", "q", papers)
        ask.assert_called_once()   # the researcher was asked, the paper was not added silently
        self.assertEqual(len(papers), 1)

    @patch("builtins.input", side_effect=AssertionError("nobody is asked"))
    @patch("llm.tools.add_doi.screen", return_value=EXCLUDE)
    @patch("llm.tools.add_doi.arxiv_api.verify_doi")
    def test_add_anyway_adds_a_bad_fit_without_asking(self, verify_doi, screen, ask):
        verify_doi.return_value = make_paper()
        papers = []
        reply = add_doi("add 1706.03762", "q", papers, add_anyway=True)
        self.assertEqual(len(papers), 1)
        self.assertIn("Added as number 1", reply)

    @patch("builtins.input", side_effect=AssertionError("nobody is asked"))
    @patch("llm.tools.add_doi.screen", return_value=EXCLUDE)
    @patch("llm.tools.add_doi.arxiv_api.verify_doi")
    def test_without_add_anyway_a_bad_fit_is_left_out_with_its_reason(self, verify_doi, screen, ask):
        verify_doi.return_value = make_paper()
        papers = []
        reply = add_doi("add 1706.03762", "q", papers, add_anyway=False)
        self.assertEqual(papers, [])
        self.assertIn("Attention Is All You Need does not seem to fit your question.", reply)
        self.assertIn("It is about something else.", reply)


if __name__ == "__main__":
    unittest.main()