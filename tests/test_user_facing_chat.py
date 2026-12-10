"""The course allows ollama.generate() only for internal steps: wherever the user talks to the LLM, the
project must use ollama.chat(). These tests pin each step that takes the user's own words, or writes the
answer the user reads in the chat, to ollama.chat, with the prompt sent as one user message."""
import unittest
from unittest.mock import patch

from llm.follow_up import clarify_papers
from llm.question import clean_question
from llm.summarizer import compare_papers, summarize_papers
from llm.tools.rephrase import rephrase

PAPERS = [
    {"title": "Air study", "numbered_abstract": "[S1] Fact about air.\n[S2] Air method."},
    {"title": "Ocean study", "numbered_abstract": "[S1] Fact about oceans.\n[S2] Ocean method."},
]
BOTH = '{"paper": 1, "sentences": ["S1"]}, {"paper": 2, "sentences": ["S1"]}'


def reply(content):
    """What ollama.chat returns, in the dict form the router and the export tool already read."""
    return {"message": {"content": content}}


def generate_not_allowed(*args, **kwargs):
    raise AssertionError("ollama.generate answered the user; the course requires ollama.chat here")


def sent_as_one_user_message(test, chat):
    messages = chat.call_args.kwargs["messages"]
    test.assertEqual([message["role"] for message in messages], ["user"])
    test.assertTrue(messages[0]["content"].strip())
    test.assertEqual(chat.call_args.kwargs["model"], "llama3.2")


class UserFacingStepsUseChatTests(unittest.TestCase):
    @patch("llm.question.ollama.generate", side_effect=generate_not_allowed)
    @patch("llm.question.ollama.chat")
    def test_cleaning_the_spoken_question(self, chat, generate):
        chat.return_value = reply('{"question": "How do self-driving cars see the road when it snows?"}')

        question = clean_question("umm so like, how do self-driving cars, you know, see the road when it snows?")

        self.assertEqual(question, "How do self-driving cars see the road when it snows?")
        sent_as_one_user_message(self, chat)

    @patch("llm.summarizer.ollama.generate", side_effect=generate_not_allowed)
    @patch("llm.summarizer.ollama.chat")
    def test_the_cited_summary(self, chat, generate):
        chat.return_value = reply(
            '{"claims": ['
            '{"text": "Industry affects air quality.", "evidence": [{"paper": 1, "sentences": ["S1"]}]},'
            '{"text": "Industry also affects marine systems.", "evidence": [{"paper": 2, "sentences": ["S1"]}]}'
            ']}'
        )

        summary = summarize_papers("How does industry affect these environments?", PAPERS)

        self.assertIn("Industry affects air quality.", summary)
        sent_as_one_user_message(self, chat)

    @patch("llm.summarizer.ollama.generate", side_effect=generate_not_allowed)
    @patch("llm.summarizer.ollama.chat")
    def test_comparing_papers(self, chat, generate):
        claim = '{"text": "Both measure pollution.", "evidence": [' + BOTH + ']}'
        chat.return_value = reply(
            '{"shared_findings": [' + claim + '], "differences": [' + claim + '], '
            '"methods": [' + claim + '], "research_gaps": [' + claim + ']}'
        )

        comparison = compare_papers("How is pollution measured?", PAPERS)

        self.assertIn("Shared findings:", comparison)
        sent_as_one_user_message(self, chat)

    @patch("llm.follow_up.ollama.generate", side_effect=generate_not_allowed)
    @patch("llm.follow_up.ollama.chat")
    def test_explaining_a_paper(self, chat, generate):
        chat.return_value = reply(
            '{"text": "The study measured air.", "evidence": [{"paper": 1, "sentences": ["S2"]}]}'
        )

        answer = clarify_papers("How does industry affect air?", "explain paper 1", PAPERS[:1])

        self.assertIn("[P1:S2]", answer)
        sent_as_one_user_message(self, chat)

    @patch("llm.tools.rephrase.ollama.generate", side_effect=generate_not_allowed)
    @patch("llm.tools.rephrase.ollama.chat")
    def test_refining_the_question(self, chat, generate):
        chat.return_value = reply(
            '{"question": "How do self-driving cars see the road when it snows or rains?"}'
        )

        question = rephrase("How do self-driving cars see the road when it snows?", "what about rain")

        self.assertIn("rains", question)
        sent_as_one_user_message(self, chat)


if __name__ == "__main__":
    unittest.main()
