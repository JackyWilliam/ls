import unittest
from types import SimpleNamespace
from unittest.mock import patch

from llm.summarizer import summarize


PAPER = "[S1] Cameras fail in fog.\n[S2] We test a LiDAR detector.\n[S3] It finds more cars."


class SummarizerTests(unittest.TestCase):
    @patch("llm.summarizer.ollama.generate")
    def test_retries_after_an_invalid_answer(self, generate):
        generate.side_effect = [
            SimpleNamespace(response='{"points": [{"text": "Too few points", "sentence": "S1"}]}'),
            SimpleNamespace(
                response=(
                    '{"points": ['
                    '{"text": "Cameras fail in fog.", "sentence": "S1"},'
                    '{"text": "The study tests a LiDAR detector.", "sentence": "S2"},'
                    '{"text": "The detector finds more cars.", "sentence": "S3"}'
                    ']}'
                )
            ),
        ]

        result = summarize(PAPER)

        self.assertEqual(
            result,
            "- Cameras fail in fog. [S1]\n"
            "- The study tests a LiDAR detector. [S2]\n"
            "- The detector finds more cars. [S3]",
        )
        self.assertEqual(generate.call_count, 2)

    @patch("llm.summarizer.ollama.generate")
    def test_rejects_sentence_labels_missing_from_the_paper(self, generate):
        bad_answer = SimpleNamespace(
            response=(
                '{"points": ['
                '{"text": "Unsupported point one.", "sentence": "S9"},'
                '{"text": "Unsupported point two.", "sentence": "S8"},'
                '{"text": "Unsupported point three.", "sentence": "S7"}'
                ']}'
            )
        )
        generate.side_effect = [bad_answer, bad_answer, bad_answer]

        with self.assertRaises(ValueError):
            summarize(PAPER)

        self.assertEqual(generate.call_count, 3)


if __name__ == "__main__":
    unittest.main()
