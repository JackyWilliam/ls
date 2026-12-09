import unittest
from types import SimpleNamespace
from unittest.mock import patch

from llm.chat import paper_numbers_from_message, use_follow_up


PAPERS = [
    {"title": "Paper one", "numbered_abstract": "[S1] One.", "abstract": "One."},
    {"title": "Paper two", "numbered_abstract": "[S1] Two.", "abstract": "Two."},
    {"title": "Paper three", "numbered_abstract": "[S1] Three.", "abstract": "Three."},
]


def state():
    return {
        "spoken": "How does pollution affect air?",
        "question": "How does pollution affect air?",
        "entries": [],
        "papers": [dict(paper) for paper in PAPERS],
        "summary": "old summary",
    }


class ChatFollowUpTests(unittest.TestCase):
    def test_extracts_only_valid_unique_paper_numbers(self):
        self.assertEqual(paper_numbers_from_message("compare 3, 1, 3, and 9", 3), [3, 1])

    @patch("llm.chat.compare_papers")
    @patch("llm.chat.classify_chat_follow_up", return_value="compare")
    def test_compare_uses_explicitly_selected_papers(self, classify, compare):
        compare.return_value = "Shared findings:\n- Result [P1:S1; P2:S1]"

        reply = use_follow_up("compare papers 1 and 3", state(), lambda request: None)

        self.assertIn("P1 = ranked paper 1", reply)
        self.assertIn("P2 = ranked paper 3", reply)
        self.assertEqual(compare.call_args.args[1][0]["title"], "Paper one")
        self.assertEqual(compare.call_args.args[1][1]["title"], "Paper three")

    @patch("llm.chat.clarify_papers", return_value="Explanation [P1:S1]")
    @patch("llm.chat.classify_chat_follow_up", return_value="clarify")
    def test_clarify_uses_named_paper(self, classify, clarify):
        reply = use_follow_up("what does paper 2 mean?", state(), lambda request: None)

        self.assertIn("Explanation [P1:S1]", reply)
        self.assertIn("paper P1", clarify.call_args.args[1])
        self.assertEqual(clarify.call_args.args[2][0]["title"], "Paper two")
        self.assertEqual(len(clarify.call_args.args[2]), 1)

    @patch("llm.chat.rephrase", return_value="How does pollution affect air and oceans?")
    @patch("llm.chat.classify_chat_follow_up", return_value="recommend")
    def test_recommendation_researches_and_replaces_state(self, classify, rephrase):
        current = state()
        replacement = {
            "spoken": "How does pollution affect air and oceans?",
            "question": "How does pollution affect air and oceans?",
            "entries": [],
            "papers": [{"title": "New paper", "link": "https://example.test"}],
        }

        reply = use_follow_up(
            "recommend related papers about oceans",
            current,
            lambda request: replacement,
        )

        self.assertIn("New paper", reply)
        self.assertIsNone(current["summary"])
        self.assertEqual(current["question"], replacement["question"])


if __name__ == "__main__":
    unittest.main()
