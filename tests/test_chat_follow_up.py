import unittest
from types import SimpleNamespace
from unittest.mock import patch

from llm.chat import paper_numbers_from_message, use_follow_up, use_rephrase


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


def searching(searched):
    """A stand-in for the search: records the question it was given and returns one new paper."""
    def research(request):
        searched.append(request["question"])
        return {"spoken": request["question"], "question": request["question"], "entries": [],
                "papers": [{"title": "New paper", "link": "https://example.test"}]}
    return research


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


    @patch("llm.chat.rephrase", return_value="umm so like, how does pollution, you know, affect air and radar?")
    @patch("llm.chat.classify_chat_follow_up", return_value="recommend")
    def test_recommendation_reply_quotes_the_cleaned_question(self, classify, rephrase):
        # The rewrite starts from the question as spoken, so it may keep "umm" and "you know"; the search
        # cleans it first, and the reply must show the question that was really searched.
        searched = {"spoken": rephrase.return_value, "question": "How does pollution affect air and radar?",
                    "entries": [], "papers": [{"title": "New paper", "link": "https://example.test"}]}

        reply = use_follow_up("recommend related papers about radar", state(), lambda request: searched)

        self.assertIn('"How does pollution affect air and radar?"', reply)
        self.assertNotIn("umm", reply)

    @patch("llm.chat.rephrase", return_value="umm so like, how does pollution, you know, affect air and rain?")
    def test_refine_reply_quotes_the_cleaned_question(self, rephrase):
        searched = {"spoken": rephrase.return_value, "question": "How does pollution affect air and rain?",
                    "entries": [], "papers": [{"title": "New paper", "link": "https://example.test"}]}

        reply = use_rephrase("what about rain", state(), lambda request: searched)

        self.assertIn('"How does pollution affect air and rain?"', reply)
        self.assertNotIn("umm", reply)

    @patch("llm.chat.classify_chat_follow_up", return_value="recommend")
    def test_recommendation_rewrites_again_until_the_new_topic_is_in(self, classify):
        searched = []
        rewrites = ["How does pollution affect air?", "How is air pollution measured with radar?"]
        with patch("llm.chat.rephrase", side_effect=rewrites) as rephrase:
            use_follow_up("recommend related papers about radar", state(),
                          searching(searched))

        self.assertEqual(searched, ["How is air pollution measured with radar?"])
        self.assertEqual(rephrase.call_count, 2)

    @patch("llm.chat.classify_chat_follow_up", return_value="recommend")
    def test_recommendation_rewrites_again_when_it_asks_for_papers(self, classify):
        # Question cleaning drops an added "what are some recommended papers on radar?" clause, and the
        # search would lose the new direction with it.
        searched = []
        rewrites = ["How does pollution affect air, and what are some recommended papers on radar?",
                    "How is air pollution measured with radar?"]
        with patch("llm.chat.rephrase", side_effect=rewrites):
            use_follow_up("recommend related papers about radar", state(),
                          searching(searched))

        self.assertEqual(searched, ["How is air pollution measured with radar?"])

    def test_refine_keeps_the_last_rewrite_when_the_topic_never_appears(self):
        # "oceans" may come back as "marine": after three tries the last rewrite is used, as before.
        searched = []
        with patch("llm.chat.rephrase", return_value="How does pollution affect marine life?") as rephrase:
            use_rephrase("what about oceans", state(),
                         searching(searched))

        self.assertEqual(searched, ["How does pollution affect marine life?"])
        self.assertEqual(rephrase.call_count, 3)

if __name__ == "__main__":
    unittest.main()
