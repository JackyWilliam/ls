import unittest
from types import SimpleNamespace
from unittest.mock import patch

from llm.follow_up import classify_follow_up
from llm.tools.rephrase import build_prompt, rephrase


class FollowUpTests(unittest.TestCase):
    @patch("llm.follow_up.ollama.generate")
    def test_identifies_cross_domain_extension(self, generate):
        generate.return_value = SimpleNamespace(response=(
            '{"intent": "extend", '
            '"new_question": "How does industry affect atmospheric and marine environments?", '
            '"source_topic": "industrial effects on the atmosphere", '
            '"target_topic": "industrial effects on marine environments", '
            '"relationship": "The same industrial activity affects two environmental media."}'
        ))

        result = classify_follow_up(
            "How does industry affect the atmospheric environment?",
            "What about its effects on the marine environment?",
        )

        self.assertEqual(result["intent"], "extend")
        self.assertIn("marine", result["new_question"])

    @patch("llm.follow_up.ollama.generate")
    def test_retries_invalid_intent_then_accepts_comparison(self, generate):
        generate.side_effect = [
            SimpleNamespace(response='{"intent": "unknown"}'),
            SimpleNamespace(response=(
                '{"intent": "compare", "new_question": "How do the selected fields compare?", '
                '"source_topic": "field one", "target_topic": "field two", '
                '"relationship": "They address related effects."}'
            )),
        ]

        result = classify_follow_up("How does field one work?", "Compare it with field two")

        self.assertEqual(result["intent"], "compare")
        self.assertEqual(generate.call_count, 2)

    @patch("llm.follow_up.ollama.generate")
    def test_retries_when_model_invents_an_unrequested_domain(self, generate):
        generate.side_effect = [
            SimpleNamespace(response=(
                '{"intent": "extend", '
                '"new_question": "How does industry affect marine and terrestrial ecosystems?", '
                '"source_topic": "atmospheric effects", "target_topic": "marine effects", '
                '"relationship": "They are environmental effects."}'
            )),
            SimpleNamespace(response=(
                '{"intent": "extend", '
                '"new_question": "How does industry affect atmospheric and marine environments?", '
                '"source_topic": "atmospheric effects", "target_topic": "marine effects", '
                '"relationship": "Industry affects both environments."}'
            )),
        ]

        result = classify_follow_up(
            "How does industry affect the atmospheric environment?",
            "What about effects on marine environments?",
        )

        self.assertNotIn("terrestrial", result["new_question"])
        self.assertEqual(generate.call_count, 2)

    def test_rephrase_prompt_contains_both_turns(self):
        prompt = build_prompt("How does industry affect air?", "What about oceans?")

        self.assertIn("How does industry affect air?", prompt)
        self.assertIn("What about oceans?", prompt)

    @patch("llm.tools.rephrase.ollama.generate")
    def test_chat_rephrase_returns_standalone_extended_question(self, generate):
        generate.return_value = SimpleNamespace(response=(
            '{"question": "How does industry affect atmospheric and marine environments?"}'
        ))

        question = rephrase("How does industry affect air?", "What about oceans?")

        self.assertIn("marine", question)

    @patch("llm.tools.rephrase.ollama.generate")
    def test_chat_rephrase_accepts_inflected_words_for_rain_follow_up(self, generate):
        generate.return_value = SimpleNamespace(response=(
            '{"question": "How do self-driving cars see the road when it is raining and also snowing?"}'
        ))

        question = rephrase(
            "How do self-driving cars see the road when it snows?",
            "What about rain?",
        )

        self.assertIn("raining", question)
        self.assertEqual(generate.call_count, 1)

    @patch("llm.tools.rephrase.ollama.generate")
    def test_chat_rephrase_retries_only_unusable_answers(self, generate):
        generate.side_effect = [
            SimpleNamespace(response='{"question": "Too short"}'),
            SimpleNamespace(response='not json'),
            SimpleNamespace(response=(
                '{"question": "How do self-driving cars see the road when it snows or rains?"}'
            )),
        ]

        question = rephrase(
            "How do self-driving cars see the road when it snows?",
            "What about rain?",
        )

        self.assertIn("snows or rains", question)
        self.assertEqual(generate.call_count, 3)


if __name__ == "__main__":
    unittest.main()
