"""Regression tests for voice-command hallucination / false-trigger bugs.

Run with:  python -m unittest discover -s tests
      or:  python -m pytest tests
"""

import datetime
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.voice_command_parser import (  # noqa: E402
    COMMAND_INITIAL_PROMPT,
    is_dictation_hallucination,
    parse_voice_command,
)


HALLUCINATION_LOGS = [
    "Ticky notes. " * 40,
    "Ticky. " * 8,
    "Ticky timer. Ticky timer.",
    "Ticky notes. Ticky notes. Ticky notes.",
]

NOISE_ONLY_LOGS = [
    "Black button on the.",
    "I'll keep going until I turn.",
    "Aron no risk guard coach.",
    "Apple pen pencil.",
    "In day.",
    "Yes and.",
    "Ah.",
    "6.39.",
    "Insert.",
    "Sunday as a.",
]


class PassiveCommandFilterTests(unittest.TestCase):
    def test_prompt_does_not_prime_whisper_hallucinations(self):
        self.assertEqual(COMMAND_INITIAL_PROMPT, "")

    def test_repeated_hallucination_loops_are_rejected(self):
        for text in HALLUCINATION_LOGS:
            with self.subTest(text=text[:40]):
                self.assertIsNone(parse_voice_command(text, require_wake_word=True))

    def test_noise_only_transcripts_are_rejected(self):
        for text in NOISE_ONLY_LOGS:
            with self.subTest(text=text):
                self.assertIsNone(parse_voice_command(text, require_wake_word=True))

    def test_soft_wake_word_cannot_fire_a_bare_intent(self):
        for text in ("Sticky time", "kitty notes", "tacky timer", "tick tasks"):
            with self.subTest(text=text):
                self.assertIsNone(parse_voice_command(text, require_wake_word=True))

    def test_greeting_makes_a_soft_wake_word_trustworthy(self):
        for text, action in (
            ("Hey sticky weather", "show_weather"),
            ("Ok sticky notes", "show_notes"),
        ):
            with self.subTest(text=text):
                cmd = parse_voice_command(text, require_wake_word=True)
                self.assertIsNotNone(cmd)
                self.assertEqual(cmd.action, action)

    def test_genuine_wake_word_commands_still_work(self):
        cases = (
            ("Ticky time", "time_peek", {}),
            ("Ticky notes", "show_notes", {}),
            ("Ticky tasks", "show_tasks", {}),
            ("Ticky timer", "open_timer", {}),
            ("Hey Ticky show tasks", "show_tasks", {}),
            ("Ticky add task buy milk", "add_task", {"title": "Buy milk"}),
        )
        for text, action, params in cases:
            with self.subTest(text=text):
                cmd = parse_voice_command(text, require_wake_word=True)
                self.assertIsNotNone(cmd)
                self.assertEqual(cmd.action, action)
                for key, value in params.items():
                    self.assertEqual(cmd.params[key], value)

    def test_misspelled_wake_word_still_parses(self):
        cmd = parse_voice_command(
            "Tiky set alarm at 7 am",
            require_wake_word=True,
            now=datetime.datetime(2026, 12, 16, 8, 0, 0),
        )
        self.assertIsNotNone(cmd)
        self.assertEqual(cmd.action, "set_reminder")
        self.assertEqual(cmd.params["hour"], 7)

    def test_hotkey_mode_does_not_need_wake_word(self):
        cmd = parse_voice_command("show tasks", require_wake_word=False)
        self.assertIsNotNone(cmd)
        self.assertEqual(cmd.action, "show_tasks")


class ScreenAwareQueryTests(unittest.TestCase):
    def test_open_ended_questions_route_to_ai(self):
        cases = (
            "Ticky what's on my screen?",
            "Ticky how do I set this up?",
            "Ticky what's this about?",
            "Ticky explain this error message",
            "Ticky read this",
        )
        for text in cases:
            with self.subTest(text=text):
                cmd = parse_voice_command(text, require_wake_word=True)
                self.assertIsNotNone(cmd)
                self.assertEqual(cmd.action, "ask_ai")
                self.assertTrue(cmd.params["query"])

    def test_deterministic_commands_are_not_hijacked(self):
        for text in ("Ticky time", "Ticky add task buy milk", "Ticky notes"):
            with self.subTest(text=text):
                cmd = parse_voice_command(text, require_wake_word=True)
                self.assertIsNotNone(cmd)
                self.assertNotEqual(cmd.action, "ask_ai")

    def test_screen_need_detector_matches_deictic_questions(self):
        from utils import screen_context

        original = screen_context.config.load_screen_awareness_enabled
        screen_context.config.load_screen_awareness_enabled = lambda *a, **k: True
        try:
            for text in (
                "what's on my screen?",
                "how do I set this up?",
                "what's this about?",
                "explain this",
                "read this",
            ):
                with self.subTest(text=text):
                    self.assertTrue(screen_context.should_attach_screen(text))
            for text in ("what time is it?", "add task buy milk", "hello"):
                with self.subTest(text=text):
                    self.assertFalse(screen_context.should_attach_screen(text))
        finally:
            screen_context.config.load_screen_awareness_enabled = original

    def test_vision_capability_detection(self):
        from utils.ai_vision import model_supports_vision

        self.assertTrue(model_supports_vision("Gemini", "gemini-1.5-flash"))
        self.assertTrue(model_supports_vision("NVIDIA NIM", "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning"))
        self.assertTrue(model_supports_vision("Ollama", "qwen3-vl:2b"))
        self.assertFalse(model_supports_vision("Groq", "openai/gpt-oss-120b"))


class DictationFilterTests(unittest.TestCase):
    def test_hallucinated_loops_are_not_typed(self):
        for text in HALLUCINATION_LOGS + ["thank you. thank you. thank you."]:
            with self.subTest(text=text[:40]):
                self.assertTrue(is_dictation_hallucination(text))

    def test_noise_phrases_are_not_typed(self):
        self.assertTrue(is_dictation_hallucination("Subtitles by the Amara Org community"))

    def test_normal_dictation_is_kept(self):
        for text in ("hello world", "buy milk tomorrow", "yes", "call mom at five"):
            with self.subTest(text=text):
                self.assertFalse(is_dictation_hallucination(text))


if __name__ == "__main__":
    unittest.main()
