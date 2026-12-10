import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from llm.tools.export import export_summary


class ExportConfirmedTests(unittest.TestCase):
    @patch("builtins.input", side_effect=AssertionError("nobody is asked"))
    @patch("llm.tools.export.check_typos", return_value=("Snow adds noise to LiDAR (Park, 2026).", True))
    def test_a_confirmed_export_saves_without_asking_and_says_what_it_did(self, _, ask):
        with tempfile.TemporaryDirectory() as folder:
            reply = export_summary("Snow adss noize to LiDAR (Park, 2026).", "snow.txt", folder, confirmed=True)

            saved = Path(folder, "snow.txt")
            self.assertEqual(saved.read_text(encoding="utf-8"), "Snow adds noise to LiDAR (Park, 2026).\n")
        self.assertIn(f"I saved your summary to {saved.resolve()}", reply)
        self.assertIn("7 words", reply)
        self.assertIn("spelling typos were fixed", reply)

    @patch("builtins.input", return_value="n")
    @patch("llm.tools.export.check_typos", return_value=("Text.", False))
    def test_the_command_line_still_asks(self, _, ask):
        with tempfile.TemporaryDirectory() as folder:
            reply = export_summary("Text.", "x.txt", folder)
        ask.assert_called_once()
        self.assertEqual(reply, "Export cancelled.")


if __name__ == "__main__":
    unittest.main()
