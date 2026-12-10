import unittest
from unittest.mock import patch

from llm.router import route


def response(tool):
    return {"message": {"content": (
        '{"tool": "' + tool + '", "length": 150, '
        '"file_name": null, "directory": null}'
    )}}


class RouterFollowUpTests(unittest.TestCase):
    @patch("llm.router.ollama.chat")
    def test_plain_scope_change_stays_rephrase(self, chat):
        chat.return_value = response("rephrase")

        choice = route("what about rain", [])

        self.assertEqual(choice["tool"], "rephrase")

    @patch("llm.router.ollama.chat")
    def test_compare_is_follow_up_even_if_model_says_summary(self, chat):
        chat.return_value = response("summary")

        choice = route("compare papers 1 and 3", [])

        self.assertEqual(choice["tool"], "follow_up")

    @patch("llm.router.ollama.chat")
    def test_recommendation_is_follow_up(self, chat):
        chat.return_value = response("none")

        choice = route("recommend related papers about marine pollution", [])

        self.assertEqual(choice["tool"], "follow_up")

    @patch("llm.router.ollama.chat")
    def test_explain_is_follow_up_when_the_model_names_a_tool_that_does_not_exist(self, chat):
        # After a comparison, llama3.2 answered "explain" three times in a row (5 of 5 real tries), and the
        # router gave up with "none" before its follow-up rule was reached.
        chat.return_value = response("explain")

        choice = route("explain paper 3 in simple words", [])

        self.assertEqual(choice["tool"], "follow_up")
        self.assertEqual(choice["length"], 150)

    @patch("llm.router.ollama.chat")
    def test_unknown_tool_without_a_follow_up_still_falls_back_to_none(self, chat):
        chat.return_value = response("explain")

        choice = route("tell me a joke", [])

        self.assertEqual(choice["tool"], "none")


if __name__ == "__main__":
    unittest.main()
