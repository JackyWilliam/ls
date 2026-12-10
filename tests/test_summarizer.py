import unittest
from types import SimpleNamespace
from unittest.mock import patch

from llm.summarizer import compare_papers, summarize, summarize_papers


def chat_reply(content):
    """What ollama.chat returns, in the dict form the code reads (output["message"]["content"])."""
    return {"message": {"content": content}}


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

    @patch("llm.summarizer.ollama.chat")
    def test_summarizes_multiple_papers_with_paper_and_sentence_citations(self, chat):
        papers = [
            {"title": "Air study", "numbered_abstract": "[S1] Fact about air. [S2] Air method."},
            {"title": "Ocean study", "numbered_abstract": "[S1] Fact about oceans. [S2] Ocean method."},
        ]
        chat.return_value = chat_reply((
            '{"claims": ['
            '{"text": "Industry affects air quality.", "evidence": [{"paper": 1, "sentences": ["S1"]}]},'
            '{"text": "Industry also affects marine systems.", "evidence": [{"paper": 2, "sentences": ["S1"]}]}'
            ']}'
        ))

        result = summarize_papers("How does industry affect these environments?", papers)

        self.assertIn("[1]", result)
        self.assertIn("[2]", result)

    @patch("llm.summarizer.ollama.chat")
    def test_cross_analysis_requires_two_papers_per_claim(self, chat):
        papers = [
            {"title": "Air study", "numbered_abstract": "[S1] Air finding.\n[S2] Air method."},
            {"title": "Ocean study", "numbered_abstract": "[S1] Ocean finding.\n[S2] Ocean method."},
        ]
        claim = ('{"text": "Comparison.", "evidence": ['
                 '{"paper": 1, "sentences": ["S1"]}, {"paper": 2, "sentences": ["S1"]}]}')
        chat.return_value = chat_reply((
            '{"shared_findings": [' + claim + '], "differences": [' + claim + '], '
            '"methods": [' + claim + '], "research_gaps": [' + claim + ']}'
        ))

        result = compare_papers("Compare the fields", papers)

        self.assertIn("Shared findings:", result)
        self.assertIn("[P1:S1; P2:S1]", result)

    @patch("llm.summarizer.ollama.chat")
    def test_cross_analysis_rejects_unknown_evidence(self, chat):
        papers = [
            {"title": "One", "numbered_abstract": "[S1] First."},
            {"title": "Two", "numbered_abstract": "[S1] Second."},
        ]
        bad = ('{"text": "Unsupported.", "evidence": ['
               '{"paper": 1, "sentences": ["S9"]}, {"paper": 2, "sentences": ["S1"]}]}')
        chat.return_value = chat_reply((
            '{"shared_findings": [' + bad + '], "differences": [' + bad + '], '
            '"methods": [' + bad + '], "research_gaps": [' + bad + ']}'
        ))

        with self.assertRaises(ValueError):
            compare_papers("Compare", papers)

        self.assertEqual(chat.call_count, 3)

    @patch("llm.summarizer.ollama.chat")
    def test_summary_text_drops_paper_labels_the_reader_cannot_see(self, chat):
        # The summary cites with [1], [2]; "P1" in a sentence points at a label the reader never sees.
        papers = [
            {"title": "Air study", "numbered_abstract": "[S1] Fact about air. [S2] Air method."},
            {"title": "Ocean study", "numbered_abstract": "[S1] Fact about oceans. [S2] Ocean method."},
            {"title": "Soil study", "numbered_abstract": "[S1] Fact about soil. [S2] The P300 signal rises."},
        ]
        chat.return_value = chat_reply((
            '{"claims": ['
            '{"text": "Industry affects air and oceans, as demonstrated by P1 and P2.", '
            '"evidence": [{"paper": 1, "sentences": ["S1"]}, {"paper": 2, "sentences": ["S1"]}]},'
            '{"text": "Soil changes too, with P3 highlighting the need for monitoring.", '
            '"evidence": [{"paper": 3, "sentences": ["S1"]}]},'
            '{"text": "In P2, marine systems are affected.", "evidence": [{"paper": 2, "sentences": ["S2"]}]},'
            '{"text": "The P300 signal rises.", "evidence": [{"paper": 3, "sentences": ["S2"]}]},'
            '{"text": "As shown in papers P1 and P3, methods differ.", '
            '"evidence": [{"paper": 1, "sentences": ["S2"]}, {"paper": 3, "sentences": ["S1"]}]}'
            ']}'
        ))

        result = summarize_papers("How does industry affect these environments?", papers)

        self.assertIn("- Industry affects air and oceans. [1] [2]", result)
        self.assertIn("- Marine systems are affected. [2]", result)
        # A label in the middle of a sentence becomes a plain phrase, so the claim (and its citation) is kept:
        # dropping such claims left too few and made the whole summary fail.
        self.assertIn("- Soil changes too, with one study highlighting the need for monitoring. [3]", result)
        # "P300" is not a paper label: there are only three papers.
        self.assertIn("- The P300 signal rises. [3]", result)
        self.assertIn("- Methods differ. [1] [3]", result)

    @patch("llm.summarizer.ollama.chat")
    def test_cross_analysis_keeps_paper_labels(self, chat):
        # The comparison lists P1, P2 ... with their papers, so the labels stay in its text.
        papers = [
            {"title": "Air study", "numbered_abstract": "[S1] Fact about air. [S2] Air method."},
            {"title": "Ocean study", "numbered_abstract": "[S1] Fact about oceans. [S2] Ocean method."},
        ]
        claim = '{"text": "P1 and P2 both measure pollution.", "evidence": [{"paper": 1, "sentences": ["S1"]}, {"paper": 2, "sentences": ["S1"]}]}'
        chat.return_value = chat_reply((
            '{"shared_findings": [' + claim + '], "differences": [' + claim + '], '
            '"methods": [' + claim + '], "research_gaps": [' + claim + ']}'
        ))

        result = compare_papers("How is pollution measured?", papers)

        self.assertIn("P1 and P2 both measure pollution.", result)

    def test_paper_labels_in_the_middle_become_plain_phrases(self):
        from llm.summarizer import _drop_paper_labels
        self.assertEqual(_drop_paper_labels("P1 and P2 introduce new datasets.", 3), "Two studies introduce new datasets.")
        self.assertEqual(_drop_paper_labels("Both P1 and P2 show this.", 3), "Both studies show this.")
        self.assertEqual(_drop_paper_labels("P1, P2 and P3 agree.", 3), "Three studies agree.")
        self.assertEqual(_drop_paper_labels("Unlike P2, radar works.", 3), "Unlike one study, radar works.")

    @patch("llm.summarizer.ollama.chat")
    def test_an_aborted_generation_counts_as_one_failed_try(self, chat):
        # Ollama stops a looping answer with HTTP 500 ("token repeat limit reached"); the next try may work.
        import ollama
        papers = [
            {"title": "Air study", "numbered_abstract": "[S1] Fact about air. [S2] Air method."},
            {"title": "Ocean study", "numbered_abstract": "[S1] Fact about oceans. [S2] Ocean method."},
        ]
        chat.side_effect = [
            ollama.ResponseError("prediction aborted, token repeat limit reached", 500),
            chat_reply((
                '{"claims": ['
                '{"text": "Industry affects air quality.", "evidence": [{"paper": 1, "sentences": ["S1"]}]},'
                '{"text": "Industry also affects marine systems.", "evidence": [{"paper": 2, "sentences": ["S1"]}]}'
                ']}')),
        ]

        result = summarize_papers("How does industry affect these environments?", papers)

        self.assertIn("[2]", result)
        self.assertEqual(chat.call_count, 2)


    @patch("llm.summarizer.ollama.chat")
    def test_summary_keeps_only_as_many_claims_as_the_length_asks_for(self, chat):
        # llama3.2 often writes more claims than asked; "120 words" must not come back as 200.
        papers = [
            {"title": "Air study", "numbered_abstract": "[S1] Fact about air.\n[S2] Air method.\n[S3] Air result."},
            {"title": "Ocean study", "numbered_abstract": "[S1] Fact about oceans.\n[S2] Ocean method.\n[S3] Ocean result."},
        ]
        claims = [("Air fact.", 1, "S1"), ("Ocean fact.", 2, "S1"), ("Air method.", 1, "S2"),
                  ("Ocean method.", 2, "S2"), ("Air result.", 1, "S3"), ("Ocean result.", 2, "S3")]
        chat.return_value = chat_reply('{"claims": [' + ",".join(
            f'{{"text": "{text}", "evidence": [{{"paper": {paper}, "sentences": ["{label}"]}}]}}'
            for text, paper, label in claims) + ']}')

        summary = summarize_papers("How does industry affect these environments?", papers, length=120)

        # 120 words is four claims, the number the prompt asks for (about 30 words each).
        self.assertEqual(summary.count("\n- ") + 1, 4)
        self.assertNotIn("Air result.", summary)

    @patch("llm.summarizer.ollama.chat")
    def test_a_short_summary_still_draws_on_two_papers(self, chat):
        # "make it shorter" halves the length; the two claims kept must not both cite the same paper.
        papers = [
            {"title": "Air study", "numbered_abstract": "[S1] Fact about air.\n[S2] Air method."},
            {"title": "Ocean study", "numbered_abstract": "[S1] Fact about oceans.\n[S2] Ocean method."},
        ]
        chat.return_value = chat_reply(
            '{"claims": ['
            '{"text": "Air fact.", "evidence": [{"paper": 1, "sentences": ["S1"]}]},'
            '{"text": "Air method.", "evidence": [{"paper": 1, "sentences": ["S2"]}]},'
            '{"text": "Ocean fact.", "evidence": [{"paper": 2, "sentences": ["S1"]}]}'
            ']}'
        )

        summary = summarize_papers("How does industry affect these environments?", papers, length=60)

        self.assertEqual(summary, "- Air fact. [1]\n- Ocean fact. [2]")

    @patch("llm.summarizer.ollama.chat")
    def test_inline_citations_in_parentheses_are_removed(self, chat):
        # llama3.2 sometimes writes "(P1 S1)" into the claim; the citation is added after the claim anyway,
        # and the label rewrite would turn it into "(one study S1)".
        papers = [
            {"title": "Air study", "numbered_abstract": "[S1] Fact about air.\n[S2] Air method."},
            {"title": "Ocean study", "numbered_abstract": "[S1] Fact about oceans.\n[S2] Ocean method."},
        ]
        chat.return_value = chat_reply(
            '{"claims": ['
            '{"text": "Sensors degrade in snow (P1 S1).", "evidence": [{"paper": 1, "sentences": ["S1"]}]},'
            '{"text": "Fusion of 3D (2021) data helps (P2:S1, P2:S2).", "evidence": [{"paper": 2, "sentences": ["S1"]}]}'
            ']}'
        )

        summary = summarize_papers("How do sensors work in snow?", papers, length=60)

        self.assertEqual(summary, "- Sensors degrade in snow. [1]\n- Fusion of 3D (2021) data helps. [2]")

if __name__ == "__main__":
    unittest.main()
