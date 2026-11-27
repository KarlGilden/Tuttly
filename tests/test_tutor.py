import unittest
from unittest.mock import Mock

from src.models.tutor import review


class TutorTests(unittest.TestCase):
    def test_returns_reply_and_correction_separately(self):
        model = Mock()
        model.invoke.return_value = {
            "reply": "Welchen Film hast du gesehen?",
            "corrections": [{
                "original": "Gestern ich habe",
                "corrected": "Gestern habe ich",
                "explanation": "The finite verb comes second.",
            }],
        }
        result = review(model, "Gestern ich habe einen Film gesehen.")
        self.assertEqual(result.corrections[0].corrected, "Gestern habe ich")
        self.assertEqual(result.reply, "Welchen Film hast du gesehen?")
        self.assertEqual(model.invoke.call_count, 1)

    def test_rejects_correction_for_invented_text(self):
        model = Mock()
        model.invoke.return_value = {"reply": "Hallo!", "corrections": [{
            "original": "invented", "corrected": "fixed", "explanation": "reason",
        }]}
        with self.assertRaises(ValueError):
            review(model, "Hallo!")

    def test_correct_text_can_have_no_corrections(self):
        model = Mock()
        model.invoke.return_value = {"reply": "Hallo!", "corrections": []}
        self.assertEqual(review(model, "Guten Tag!").corrections, [])

    def test_blank_input_never_calls_model(self):
        model = Mock()
        with self.assertRaises(ValueError):
            review(model, "  ")
        model.invoke.assert_not_called()

    def test_provider_failure_is_not_retried(self):
        model = Mock()
        model.invoke.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            review(model, "Hallo!")
        self.assertEqual(model.invoke.call_count, 1)


if __name__ == "__main__":
    unittest.main()
