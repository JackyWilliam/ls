import unittest

from main import analysis_selection, choose_papers


PAPERS = [
    {"title": "Air A", "arxiv_id": "1111.11111", "doi": "10.48550/arXiv.1111.11111"},
    {"title": "Air B", "arxiv_id": "2222.22222", "doi": "10.48550/arXiv.2222.22222"},
    {"title": "Marine A", "arxiv_id": "3333.33333", "doi": "10.48550/arXiv.3333.33333"},
]


class MainAnalysisSelectionTests(unittest.TestCase):
    def test_selects_by_position_id_and_title_without_duplicates(self):
        selected = choose_papers(PAPERS, [1, "3333.33333", "Air A"])

        self.assertEqual(selected, [PAPERS[0], PAPERS[2]])

    def test_normalizes_groups_to_selected_paper_positions(self):
        selected, groups = analysis_selection(
            PAPERS,
            {"paper_groups": {"atmosphere": [1, 2], "marine": [3]}},
        )

        self.assertEqual(selected, PAPERS)
        self.assertEqual(groups, {"atmosphere": [1, 2], "marine": [3]})

    def test_rejects_non_list_selection(self):
        with self.assertRaises(ValueError):
            choose_papers(PAPERS, 1)


if __name__ == "__main__":
    unittest.main()
