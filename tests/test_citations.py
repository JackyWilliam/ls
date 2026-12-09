import unittest

from llm.tools.citations import format_citations, in_text, reference


DOE = {"title": "Seeing through snow", "authors": ["Jane A. Doe", "Kim Lee", "Min Park"],
       "year": "2020", "doi": "10.48550/arXiv.2001.00001"}
SILVA = {"title": "Cameras in rain", "authors": ["Ana Silva"], "year": "2021",
         "doi": "10.48550/arXiv.2101.00002"}
PAIR = {"title": "Fog and radar", "authors": ["Bo Chen", "Li Wang"], "year": "2022",
        "doi": "10.48550/arXiv.2201.00003"}

# A paper with 25 authors, like the big papers that arXiv often has.
MANY = {"title": "A very large study", "authors": [f"Author {letter}. Name{number}" for number, letter
                                                    in zip(range(1, 26), "ABCDEFGHIJKLMNOPQRSTUVWXY")],
        "year": "2023", "doi": "10.48550/arXiv.2301.00004"}


class InTextTests(unittest.TestCase):
    def test_one_two_and_three_authors_in_each_style(self):
        self.assertEqual(in_text(SILVA, "APA"), "(Silva, 2021)")
        self.assertEqual(in_text(PAIR, "APA"), "(Chen & Wang, 2022)")
        self.assertEqual(in_text(DOE, "APA"), "(Doe et al., 2020)")
        self.assertEqual(in_text(PAIR, "MLA"), "(Chen and Wang)")
        self.assertEqual(in_text(DOE, "MLA"), "(Doe et al.)")
        self.assertEqual(in_text(PAIR, "Chicago"), "(Chen and Wang 2022)")
        self.assertEqual(in_text(DOE, "Chicago"), "(Doe et al. 2020)")


class ReferenceTests(unittest.TestCase):
    def test_the_examples_in_the_docstring(self):
        self.assertEqual(reference(DOE, "APA"),
                         "Doe, J. A., Lee, K., & Park, M. (2020). Seeing through snow. arXiv. "
                         "https://doi.org/10.48550/arXiv.2001.00001")
        self.assertEqual(reference(DOE, "MLA"),
                         'Doe, Jane A., et al. "Seeing through snow." arXiv, 2020, '
                         "https://doi.org/10.48550/arXiv.2001.00001.")
        self.assertEqual(reference(DOE, "Chicago"),
                         'Doe, Jane A., Kim Lee, and Min Park. 2020. "Seeing through snow." arXiv. '
                         "https://doi.org/10.48550/arXiv.2001.00001.")

    def test_a_name_ending_in_an_initial_gets_one_period(self):
        paper = {"title": "Alone", "authors": ["Geoffrey E. Hinton"], "year": "2012", "doi": ""}
        self.assertEqual(reference(paper, "MLA"), 'Hinton, Geoffrey E. "Alone." arXiv, 2012.')
        self.assertEqual(reference(paper, "Chicago"), 'Hinton, Geoffrey E. 2012. "Alone." arXiv.')

    def test_a_question_title_keeps_its_question_mark(self):
        paper = dict(SILVA, title="Do cameras see rain?")
        self.assertIn("Do cameras see rain? arXiv.", reference(paper, "APA"))
        self.assertIn('"Do cameras see rain?" arXiv', reference(paper, "MLA"))

    def test_missing_authors_year_and_link(self):
        paper = {"title": "No details", "authors": [], "year": "", "doi": ""}
        self.assertEqual(reference(paper, "APA"), "Unknown. (n.d.). No details. arXiv.")
        self.assertEqual(reference(paper, "MLA"), 'Unknown. "No details." arXiv.')
        self.assertEqual(reference(paper, "Chicago"), 'Unknown. n.d. "No details." arXiv.')

    def test_a_one_word_name_has_no_empty_initials(self):
        paper = dict(SILVA, authors=["Aristotle"])
        self.assertTrue(reference(paper, "APA").startswith("Aristotle. (2021)."))

    def test_name_suffixes_particles_and_hyphens(self):
        heath = dict(SILVA, authors=["Robert W. Heath Jr."])
        self.assertEqual(in_text(heath, "APA"), "(Heath, 2021)")
        self.assertTrue(reference(heath, "APA").startswith("Heath, R. W., Jr. (2021)."))
        self.assertTrue(reference(heath, "MLA").startswith("Heath, Robert W., Jr. "))
        maaten = dict(SILVA, authors=["Laurens van der Maaten"])
        self.assertEqual(in_text(maaten, "Chicago"), "(van der Maaten 2021)")
        self.assertTrue(reference(maaten, "APA").startswith("van der Maaten, L. (2021)."))
        dupont = dict(SILVA, authors=["Jean-Pierre Dupont"])
        self.assertTrue(reference(dupont, "APA").startswith("Dupont, J.-P. (2021)."))

    def test_double_quotes_inside_a_title_become_single_quotes(self):
        paper = dict(SILVA, title='Why "attention" matters')
        self.assertIn('''"Why 'attention' matters."''', reference(paper, "MLA"))
        self.assertIn('''"Why 'attention' matters."''', reference(paper, "Chicago"))

    def test_apa_shortens_21_or_more_authors(self):
        entry = reference(MANY, "APA")
        self.assertIn("Name19, A. S., . . . Name25, A. Y. (2023).", entry)
        self.assertNotIn("Name20", entry)

    def test_chicago_shortens_7_or_more_authors(self):
        self.assertTrue(reference(MANY, "Chicago").startswith(
            "Name1, Author A., Author B. Name2, Author C. Name3, et al. 2023."))


class FormatCitationsTests(unittest.TestCase):
    def test_replaces_numbers_and_lists_each_paper_once_in_alphabetical_order(self):
        result = format_citations("Snow scatters LiDAR [2]. Rain blurs cameras [1]. Again [2].",
                                  [SILVA, DOE], "APA")
        text, references = result.split("\n\nReferences (APA)\n")
        self.assertEqual(text, "Snow scatters LiDAR (Doe et al., 2020). Rain blurs cameras (Silva, 2021). "
                               "Again (Doe et al., 2020).")
        self.assertEqual(references.splitlines(), [reference(DOE, "APA"), reference(SILVA, "APA")])

    def test_same_first_author_is_sorted_by_first_name_then_coauthors_then_year(self):
        zhe = {"title": "Z", "authors": ["Zhe Wang"], "year": "2019", "doi": ""}
        anan = {"title": "A", "authors": ["Anan Wang"], "year": "2021", "doi": ""}
        alone = {"title": "Alone", "authors": ["Jane Doe"], "year": "2021", "doi": ""}
        together = {"title": "Together", "authors": ["Jane Doe", "Kim Lee"], "year": "2019", "doi": ""}
        result = format_citations("a [1]. b [2]. c [3]. d [4].", [zhe, anan, together, alone], "APA")
        self.assertEqual(result.split("References (APA)\n")[1].splitlines(),
                         ["Doe, J. (2021). Alone. arXiv.", "Doe, J., & Lee, K. (2019). Together. arXiv.",
                          "Wang, A. (2021). A. arXiv.", "Wang, Z. (2019). Z. arXiv."])

    def test_a_number_with_no_paper_is_dropped_without_a_stray_space(self):
        result = format_citations("Snow scatters LiDAR [1]. Made up [7].", [DOE], "MLA")
        self.assertTrue(result.startswith("Snow scatters LiDAR (Doe et al.). Made up.\n"))

    def test_style_names_in_any_case_and_unknown_styles(self):
        self.assertIn("Works Cited (MLA)", format_citations("A [1].", [DOE], "mla"))
        self.assertIn("Bibliography (Chicago)", format_citations("A [1].", [DOE], "CHICAGO"))
        self.assertIn("References (APA)", format_citations("A [1].", [DOE], "Harvard"))

    def test_the_summary_itself_is_not_changed(self):
        summary = "Snow scatters LiDAR [1]."
        format_citations(summary, [DOE], "Chicago")
        self.assertEqual(summary, "Snow scatters LiDAR [1].")


if __name__ == "__main__":
    unittest.main()
