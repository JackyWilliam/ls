import unittest
from types import SimpleNamespace
from unittest.mock import patch

from llm.summarizer import compare_papers, summarize, summarize_papers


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

    @patch("llm.summarizer.ollama.generate")
    def test_summarizes_multiple_papers_with_paper_and_sentence_citations(self, generate):
        papers = [
            {"title": "Air study", "numbered_abstract": "[S1] Fact about air. [S2] Air method."},
            {"title": "Ocean study", "numbered_abstract": "[S1] Fact about oceans. [S2] Ocean method."},
        ]
        generate.return_value = SimpleNamespace(response=(
            '{"claims": ['
            '{"text": "Industry affects air quality.", "evidence": [{"paper": 1, "sentences": ["S1"]}]},'
            '{"text": "Industry also affects marine systems.", "evidence": [{"paper": 2, "sentences": ["S1"]}]}'
            ']}'
        ))

        result = summarize_papers("How does industry affect these environments?", papers)

        self.assertIn("[1]", result)
        self.assertIn("[2]", result)

    @patch("llm.summarizer.ollama.generate")
    def test_cross_analysis_requires_two_papers_per_claim(self, generate):
        papers = [
            {"title": "Air study", "numbered_abstract": "[S1] Air finding.\n[S2] Air method."},
            {"title": "Ocean study", "numbered_abstract": "[S1] Ocean finding.\n[S2] Ocean method."},
        ]
        claim = ('{"text": "Comparison.", "evidence": ['
                 '{"paper": 1, "sentences": ["S1"]}, {"paper": 2, "sentences": ["S1"]}]}')
        generate.return_value = SimpleNamespace(response=(
            '{"shared_findings": [' + claim + '], "differences": [' + claim + '], '
            '"methods": [' + claim + '], "research_gaps": [' + claim + ']}'
        ))

        result = compare_papers("Compare the fields", papers)

        self.assertIn("Shared findings:", result)
        self.assertIn("[P1:S1; P2:S1]", result)

    @patch("llm.summarizer.ollama.generate")
    def test_cross_analysis_rejects_unknown_evidence(self, generate):
        papers = [
            {"title": "One", "numbered_abstract": "[S1] First."},
            {"title": "Two", "numbered_abstract": "[S1] Second."},
        ]
        bad = ('{"text": "Unsupported.", "evidence": ['
               '{"paper": 1, "sentences": ["S9"]}, {"paper": 2, "sentences": ["S1"]}]}')
        generate.return_value = SimpleNamespace(response=(
            '{"shared_findings": [' + bad + '], "differences": [' + bad + '], '
            '"methods": [' + bad + '], "research_gaps": [' + bad + ']}'
        ))

        with self.assertRaises(ValueError):
            compare_papers("Compare", papers)

        self.assertEqual(generate.call_count, 3)


if __name__ == "__main__":
    unittest.main()
