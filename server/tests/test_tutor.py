import unittest
from logging import getLogger
from types import SimpleNamespace
from unittest.mock import Mock

from src.core.generation.kernel import Kernel
from src.core.models.chat.session import Session
from src.core.services.tutor_service import ChatbotContent, ReviewerContent, TutorService


class TutorTests(unittest.TestCase):
    def setUp(self):
        self.chat_model = Mock()
        self.review_model = Mock()
        self.chat_model.invoke.return_value = self.provider_response({"reply": "Hallo!"})
        self.review_model.invoke.return_value = self.provider_response({"corrections": []})
        logger = getLogger(__name__)
        self.tutor = TutorService(
            Kernel[ChatbotContent](self.chat_model, "mock", "test", logger),
            Kernel[ReviewerContent](self.review_model, "mock", "test", logger),
            Session(),
            logger,
        )

    @staticmethod
    def provider_response(parsed):
        return {
            "parsed": parsed,
            "parsing_error": None,
            "raw": SimpleNamespace(usage_metadata={}, response_metadata={}),
        }

    def test_returns_reply_and_correction_separately(self):
        self.chat_model.invoke.return_value = self.provider_response(
            {"reply": "Welchen Film hast du gesehen?"}
        )
        self.review_model.invoke.return_value = self.provider_response({
            "corrections": [{
                "original": "Gestern ich habe",
                "corrected": "Gestern habe ich",
                "explanation": "The finite verb comes second.",
                "category": "grammar:word_order",
            }],
        })

        result = self.tutor.get_chat_response("Gestern ich habe einen Film gesehen.")

        self.assertEqual(result.corrections[0].corrected, "Gestern habe ich")
        self.assertEqual(result.reply, "Welchen Film hast du gesehen?")

    def test_rejects_correction_for_invented_text(self):
        self.review_model.invoke.return_value = self.provider_response({
            "corrections": [{
                "original": "invented",
                "corrected": "fixed",
                "explanation": "Change the word choice.",
                "category": "word_choice",
            }],
        })
        with self.assertRaisesRegex(ValueError, "does not quote"):
            self.tutor.get_chat_response("Hallo!")

    def test_correct_text_can_have_no_corrections(self):
        self.assertEqual(self.tutor.get_chat_response("Guten Tag!").corrections, [])

    def test_blank_input_never_calls_model(self):
        with self.assertRaises(ValueError):
            self.tutor.get_chat_response("  ")
        self.chat_model.invoke.assert_not_called()
        self.review_model.invoke.assert_not_called()

    def test_provider_failure_is_not_retried(self):
        self.chat_model.invoke.side_effect = TimeoutError()
        with self.assertLogs(__name__, level="ERROR"), self.assertRaises(TimeoutError):
            self.tutor.get_chat_response("Hallo!")
        self.chat_model.invoke.assert_called_once()


if __name__ == "__main__":
    unittest.main()
