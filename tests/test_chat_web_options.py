"""Options a caller other than the terminal (the web page) passes through llm/chat.py run_tool.

In the command-line chat these keys are never in the router's choice, so the tools ask as before.
"""
import unittest
from unittest.mock import patch

from llm.chat import run_tool


def state():
    return {"spoken": "q", "question": "q", "entries": [], "papers": [], "summary": "A finding [1].",
            "length": 150, "style": "APA"}


def choice(tool, **extra):
    return {"tool": tool, "length": 150, "style": None, "file_name": None, "directory": None, **extra}


class RunToolWebOptionsTests(unittest.TestCase):
    @patch("llm.chat.add_doi", return_value="Added as number 1: A paper")
    def test_add_anyway_reaches_add_doi(self, add_doi):
        run_tool(choice("add_doi", add_anyway=True), "add 1706.03762", state(), None)
        self.assertTrue(add_doi.call_args.kwargs["add_anyway"])

    @patch("llm.chat.add_doi", return_value="Added as number 1: A paper")
    def test_the_router_choice_keeps_asking(self, add_doi):
        run_tool(choice("add_doi"), "add 1706.03762", state(), None)
        self.assertIsNone(add_doi.call_args.kwargs["add_anyway"])

    @patch("llm.chat.export_summary", return_value="I saved your summary to /x/summary.txt")
    @patch("llm.chat.format_citations", return_value="A finding (Doe, 2020).")
    def test_confirmed_export_reaches_export_summary(self, _, export_summary):
        run_tool(choice("export", file_name="snow.txt", directory="/tmp/exports", confirmed=True), "export", state(), None)
        self.assertEqual(export_summary.call_args.args, ("A finding (Doe, 2020).", "snow.txt", "/tmp/exports"))
        self.assertTrue(export_summary.call_args.kwargs["confirmed"])


if __name__ == "__main__":
    unittest.main()
