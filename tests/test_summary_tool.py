import unittest
from unittest.mock import patch

from llm.tools.summary import build_prompt, paper_number, sentence_count, summarize_papers


def chat_reply(content):
    """What ollama.chat returns, in the dict form the code reads (output["message"]["content"])."""
    return {"message": {"content": content}}


class SummaryToolTests(unittest.TestCase):
    def test_small_lengths_still_request_two_sentences(self):
        self.assertEqual(sentence_count(20), 2)
        self.assertEqual(sentence_count(100), 4)

    def test_paper_number_accepts_common_model_formats(self):
        self.assertEqual(paper_number("[2]", 3), 2)
        self.assertIsNone(paper_number("P9", 3))

    def test_prompt_contains_selected_papers(self):
        prompt = build_prompt(
            "Compare them",
            [{"title": "One", "abstract": "First."}, {"title": "Two", "abstract": "Second."}],
            80,
        )
        self.assertIn("[1] One", prompt)
        self.assertIn("[2] Two", prompt)

    @patch("llm.summarizer.ollama.chat")
    def test_chat_summary_uses_evidence_grounded_core(self, chat):
        papers = [
            {"title": "One", "numbered_abstract": "[S1] First.", "abstract": "First."},
            {"title": "Two", "numbered_abstract": "[S1] Second.", "abstract": "Second."},
        ]
        chat.return_value = chat_reply((
            '{"claims": ['
            '{"text": "First finding.", "evidence": [{"paper": 1, "sentences": ["S1"]}]},'
            '{"text": "Second finding.", "evidence": [{"paper": 2, "sentences": ["S1"]}]}'
            ']}'
        ))

        result = summarize_papers("What do they find?", papers, 80)

        self.assertIn("[1]", result)
        self.assertIn("[2]", result)


if __name__ == "__main__":
    unittest.main()
